"""Kinetica (https://github.com/EZ-eta/kinetica, GPL-3.0, engine unmodified) as an open bench
submission: reads records.jsonl, writes <out>/predictions.jsonl and <out>/submission.json.

  python run.py records.jsonl lexicon.txt OUT [--no-lm | --merge-lexicon] [--jobs 3]

With its language model: Kinetica's own English word list and bigrams, the previous word as
context (--merge-lexicon also adds the bench lexicon's words Kinetica lacks, each at the count
Kinetica's list has at that word's frequency rank there; with AOSP's 160,000 words that reads
worse). --no-lm: the bench lexicon alone at
one flat count (the vocabulary a decoder without a language model is compared on), no
bigrams, no context.

Set KINETICA (a Kinetica checkout, default ~/src/ext/kinetica), JAVA (default java) and
BENCH_JAR (default bench.jar beside this file; build.sh builds it)."""
import argparse, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINETICA = Path(os.environ.get('KINETICA', Path.home() / 'src/ext/kinetica'))
DICTS = KINETICA / 'app/src/main/assets/dictionaries'
JAVA = os.environ.get('JAVA', 'java')
JAR = Path(os.environ.get('BENCH_JAR', HERE / 'bench.jar'))


def strip(w):
    return ''.join(c for c in w.lower() if c.isalpha())


def words(lexicon, flat, merge=True):
    if flat:
        done = set()
        return [(w, 1000) for w in (l.split('\t')[0] for l in open(lexicon, encoding='utf-8') if l.strip())
                if not (w.lower() in done or done.add(w.lower()))]
    kin = [l.rstrip('\n').split('\t') for l in open(DICTS / 'en_wordlist.txt', encoding='utf-8')]
    kin = [f for f in kin if len(f) >= 2 and f[1].isdigit()]
    counts = sorted((int(f[1]) for f in kin), reverse=True)
    known = {strip(f[0]) for f in kin}
    bench = [l.split('\t') for l in open(lexicon, encoding='utf-8')]
    bench = sorted(((int(f[1]), f[0]) for f in bench if len(f) >= 2 and f[1].strip().isdigit()), key=lambda t: -t[0])
    rows = [(f[0], int(f[1])) for f in kin]
    seen = set(known)
    for rank, (_, w) in enumerate(bench if merge else []):
        if strip(w) in seen: continue
        seen.add(strip(w)); rows.append((w, counts[min(rank, len(counts) - 1)]))
    return rows


def line(r):
    keys = ';'.join(f"{k['letter']},{k['x']},{k['y']},{k['width']},{k['height']}" for k in r['keys']
                    if len(k['letter']) == 1 and (k['letter'].isalpha() or k['letter'] == "'"))
    st = ';'.join(','.join(f"{p['time'] * 1000:.1f},{p['x']:.2f},{p['y']:.2f}" for p in s['samples']) for s in r['strokes'])
    prev = (r['context'] or [''])[-1]
    return f"{r['id']}\t{prev}\t{keys}\t{st}\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('records', type=Path); ap.add_argument('lexicon', type=Path); ap.add_argument('out', type=Path)
    ap.add_argument('--no-lm', action='store_true')
    ap.add_argument('--merge-lexicon', action='store_true', help="with its language model: add the bench lexicon's words Kinetica lacks")
    ap.add_argument('--jobs', type=int, default=3)
    a = ap.parse_args()
    work = a.out / 'work'; work.mkdir(parents=True, exist_ok=True)
    with open(work / 'words.txt', 'w', encoding='utf-8') as f:
        for w, n in words(a.lexicon, a.no_lm, merge=a.merge_lexicon): f.write(f'{w}\t{n}\n')
    recs = [json.loads(l) for l in open(a.records, encoding='utf-8') if l.strip()]
    recs = [r for r in recs if r['strokes']]
    parts = [recs[i::a.jobs] for i in range(a.jobs)]
    def run(i):
        (work / f'in{i}.tsv').write_text(''.join(map(line, parts[i])), encoding='utf-8')
        subprocess.run([JAVA, '-Xmx1500m', '-cp', str(JAR), 'BenchKt', str(work / 'words.txt'),
                        '-' if a.no_lm else str(DICTS / 'en_bigrams.txt'), str(work / f'in{i}.tsv'),
                        'noctx' if a.no_lm else 'lm', str(work / f'out{i}.tsv')],
                       check=True, stderr=open(work / f'err{i}.log', 'w'))
    with ThreadPoolExecutor(a.jobs) as ex: list(ex.map(run, range(a.jobs)))
    n = 0
    with open(a.out / 'predictions.jsonl', 'w', encoding='utf-8') as f:
        for i in range(a.jobs):
            for l in open(work / f'out{i}.tsv', encoding='utf-8'):
                rid, _, cands = l.rstrip('\n').partition('\t')
                f.write(json.dumps(dict(id=rid, candidates=[c for c in cands.split(',') if c])) + '\n'); n += 1
    lm = not a.no_lm
    json.dump(dict(name='kinetica', language_model=lm,
                   description='Kinetica 3.1.0 (bb6d29a), engine unmodified; ' +
                   ('its own English word list and bigrams, the previous word as context' + (', bench lexicon words it lacks added at rank-matched counts' if a.merge_lexicon else '')
                    if lm else 'the bench lexicon at one flat count, no bigrams, no context'),
                   trained_on='hand-tuned, not trained'), open(a.out / 'submission.json', 'w'), indent=1)
    print(f'{n} predictions -> {a.out}', file=sys.stderr)


if __name__ == '__main__':
    main()
