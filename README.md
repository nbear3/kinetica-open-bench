# Kinetica on the open swipe bench

Runs the touch engine and word predictor of
[Kinetica 3.1.0 at commit `bb6d29a`](https://github.com/EZ-eta/kinetica/tree/bb6d29a3848043922483fd944bff4d0f657b2d7b)
over the open swipe bench's `records.jsonl`. It writes a submission: `predictions.jsonl` and
`submission.json`. Kinetica's engine is used as is, unmodified. This is the bench's reference entry.

## Build

Needs JDK 17+, `kotlinc` and Python 3.8+.

```sh
git clone https://github.com/EZ-eta/kinetica ~/src/ext/kinetica
git -C ~/src/ext/kinetica checkout bb6d29a3848043922483fd944bff4d0f657b2d7b
./build.sh                                     # KINETICA=<checkout> if it lives elsewhere
```

## Run

```sh
python run.py records.jsonl lexicon.txt OUT            # with its language model
python run.py records.jsonl lexicon.txt OUT --no-lm    # without
```

- **With its language model:** Kinetica's own English word list and bigrams, with the
  previous word as context.
- **`--no-lm`:** the bench lexicon alone at one flat count, with no bigrams and no context.
- **`--merge-lexicon`** (with the language model): also adds the bench lexicon's words that
  Kinetica lacks.
- **`--jobs N`:** splits the records across N JVMs (default 3).

Environment variables:
- `KINETICA`: the Kinetica checkout (default `~/src/ext/kinetica`).
- `JAVA`: the Java binary (default `java`).
- `BENCH_JAR`: the built jar (default `bench.jar` beside `run.py`).

## Licence

GPL-3.0 (see `LICENSE`).
