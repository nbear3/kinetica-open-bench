// Runs Kinetica's touch engine and word predictor, unmodified (GPL-3.0), over open bench words.
// args: dictionary, bigrams (or -), words.tsv (id, previous word, keys, strokes), lm|noctx, out.tsv (id, candidates)
import com.kinetica.keyboard.engine.*
import com.kinetica.keyboard.engine.models.*
import java.io.File

fun geometryOf(keys: List<List<String>>): Pair<KeyboardGeometry, Float> {
    data class K(val c: Char, val x: Float, val y: Float, val w: Float, val h: Float)
    val ks = keys.map { K(it[0][0], it[1].toFloat(), it[2].toFloat(), it[3].toFloat(), it[4].toFloat()) }
    // Tile hit rects as a phone keyboard does: each letter's cell spans the key pitch, gaps
    // included. The apostrophe key (right of L on the phone layouts) is added as Kinetica adds
    // its own (withApostropheKey): its own width, from the letter cell beside it.
    val letters = ks.filter { it.c.isLetter() }
    val rows = letters.groupBy { Math.round(it.y) }.toSortedMap()
    val rowYs = rows.keys.map { it.toFloat() }
    val rowPitch = if (rowYs.size > 1) (rowYs.last() - rowYs.first()) / (rowYs.size - 1) else ks[0].h
    val pitches = rows.values.flatMap { r -> r.sortedBy { it.x }.zipWithNext { a, b -> b.x - a.x } }.sorted()
    val pitch = pitches[pitches.size / 2]
    val rects = letters.map { floatArrayOf(it.x - pitch / 2, it.y - rowPitch / 2, it.x + pitch / 2, it.y + rowPitch / 2) }
    val codes = letters.map { Alphabet.LATIN.codeOf(it.c) }.toIntArray()
    val left = rects.minOf { it[0] }; val right = rects.maxOf { it[2] }
    var g = KeyboardGeometry.fromPx(pitch, (left + right) / 2, rects, codes)
    ks.firstOrNull { it.c == '\'' }?.let { a ->
        val top = a.y - rowPitch / 2; val bottom = a.y + rowPitch / 2
        val besideLeft = rects.filter { it[1] < bottom && top < it[3] && it[0] < a.x }.maxOfOrNull { it[2] } ?: Float.NEGATIVE_INFINITY
        val besideRight = rects.filter { it[1] < bottom && top < it[3] && it[2] > a.x }.minOfOrNull { it[0] } ?: Float.POSITIVE_INFINITY
        val l = maxOf(a.x - a.w / 2, besideLeft); val r = minOf(a.x + a.w / 2, besideRight)
        if (r > l) g = g.withApostropheKey(floatArrayOf(l / pitch, top / pitch, r / pitch, bottom / pitch))
    }
    return g to pitch
}

fun main(args: Array<String>) {
    val dict = File(args[0]).bufferedReader().use { DictionaryLoader.load(it) }
    val bigrams = if (args[1] == "-") BigramTable.EMPTY else File(args[1]).bufferedReader().use { DictionaryLoader.loadBigrams(it, dict.trie) }
    val useContext = args[3] == "lm"
    val out = File(args[4]).printWriter()
    for (line in File(args[2]).readLines()) {
        val f = line.split('\t')
        val (g, _) = geometryOf(f[2].split(';').map { it.split(',') })
        val predictor = WordPredictor(dict.trie, bigrams, g, dict.forms)
        val tokens = ArrayList<InputToken>()
        val engine = GestureEngine(object : GestureEngine.Listener {
            override fun onTokenFinalized(token: InputToken) { tokens.add(token) }
            override fun onKeyTransition(streamId: StreamId, code: Int) {}
            override fun onAllPointersUp() {}
        })
        engine.maxPointers = 2
        engine.setGeometry(g, KineticaConstants.TAP_MAX_DISP_DP)   // iOS points ~ dp
        data class E(val t: Long, val kind: Int, val id: Int, val x: Float, val y: Float)
        val ev = ArrayList<E>()
        f[3].split(';').forEachIndexed { id, s ->
            val v = s.split(',').map { it.toFloat() }
            val n = v.size / 3
            for (i in 0 until n) {
                val kind = if (i == 0) 0 else if (i == n - 1) 2 else 1
                ev.add(E(1000L + Math.round(v[3 * i]).toLong(), kind, id, v[3 * i + 1], v[3 * i + 2]))
            }
            if (n == 1) ev.add(E(1000L + Math.round(v[0]).toLong() + 1, 2, id, v[1], v[2]))
        }
        ev.sortWith(compareBy<E>({ it.t }, { it.kind }))
        for (e in ev) when (e.kind) {
            0 -> engine.onPointerDown(e.id, e.x, e.y, e.t, snap = true)
            1 -> engine.onPointerMove(e.id, e.x, e.y, e.t)
            else -> engine.onPointerUp(e.id, e.x, e.y, e.t)
        }
        val ctx = if (useContext && f[1].isNotEmpty()) listOf(f[1]) else emptyList()
        val cands = try { predictor.decode(tokens, ctx) } catch (ex: Exception) { System.err.println("${f[0]}: $ex"); emptyList() }
        out.println("${f[0]}\t" + cands.take(10).joinToString(",") { it.word.lowercase() })
    }
    out.close()
}
