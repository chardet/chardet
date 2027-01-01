Performance
===========

Benchmarked against 3,137 test files from the
`chardet test suite <https://github.com/chardet/test-data>`_. All
detectors evaluated with the same equivalence rules. Numbers below are
CPython 3.14 unless noted. The chardet 7.8.0, charset-normalizer, and
cchardet rows were measured for this release; the rows for older chardet
releases are from November 2026. Timing 7.7.0 again alongside 7.8.0 gave
a figure within 2% of November's.

.. note::

   Every number on this page was measured on an **Apple M4 Max (14
   cores)**, and every table but `Large Inputs`_ uses the
   3,137-file test suite. Each detector is timed on its own, one after
   another. Earlier editions timed several at once, which made each
   about 13% slower than timing it alone, and a detector whose result
   was cached was not rerun, so chardet's uncontended time sat beside
   contended times for charset-normalizer and cchardet. Absolute
   timings are **not** comparable against numbers published in older
   versions of these docs: the hardware, the corpus, and the timing
   method have all changed. A figure that improved between releases may
   reflect the faster machine, the larger corpus, the faster code, or
   any combination. Comparisons *within* a table are
   valid --- every detector, Python version, and build in a given table
   was measured on the same machine against the same files.  Every
   detector receives the complete file bytes and applies its own
   defaults; chardet examines at most the first 200 KB (``max_bytes``),
   charset-normalizer applies its own chunk sampling.

Detecting a superset of the expected encoding is counted as correct,
since the superset decodes the data without loss (e.g., detecting
Windows-1252 when the expected answer is ISO-8859-1, or GB18030 when
the expected answer is GB2312). Byte-order variants of the same
encoding (e.g., UTF-16-LE vs UTF-16) are also treated as equivalent.
These rules are applied equally to all detectors.

chardet's statistical models are trained on CulturaX, MADLAD-400, and
Wikipedia data. Test files are excluded from training via content
fingerprinting to prevent train/test overlap (verified by
``scripts/verify_no_overlap.py``).

Accuracy
--------

.. list-table::
   :header-rows: 1
   :widths: 30 15 15 15

   * - Detector
     - Correct
     - Accuracy
     - Speed
   * - **chardet 7.8.0 (mypyc)**
     - **3128/3137**
     - **99.7%**
     - **4,183 files/s**
   * - chardet 6.0.0
     - 2551/3137
     - 81.3%
     - 9 files/s
   * - charset-normalizer 3.5.3 (mypyc)
     - 2691/3137
     - 85.8%
     - 4,256 files/s
   * - cchardet 3.2.0
     - 1877/3137
     - 59.8%
     - 4,553 files/s

The suite's 8 binary files count as correct for any detector that
declines them (``encoding=None``).  chardet additionally identifies
their format --- every result carries a ``mime_type``, matched against
80+ magic-number signatures --- which no other detector here offers.
That is a capability rather than an accuracy difference, so it appears
nowhere else in these tables; see :doc:`supported-mime-types`.

chardet leads all detectors on accuracy: **+18.4pp** vs chardet 6.0.0,
**+13.9pp** vs charset-normalizer 3.5.3, and **+39.9pp** vs cchardet 3.2.0.
cchardet has about 9% higher aggregate throughput and the lowest
median, and it detects 39.9pp fewer files correctly.

One capability difference is big enough to move that headline: 144 of
the 3,137 files (4.6%) are BOM-less utf-7, which charset-normalizer
documents as out of scope for detection (utf-7 sits in its
supported-encodings inventory, but is only identified when a signature
announces it --- the four *signed* utf-7 files in the suite it does
detect).  chardet detects all 144; charset-normalizer detects none of
them.  Scored without those files, charset-normalizer reaches 89.9%
(2691/2993) while chardet stays at 99.7% (2984/2993), so the +13.9pp
lead reads as +9.8pp for anyone who takes BOM-less utf-7 off the
table.

Strict (Exact-Match) Scoring
----------------------------

The numbers above credit supersets, byte-order variants, and
decoded-output equivalence. Other detectors publish accuracy scored on
exact matches only, so those figures are not directly comparable to
ours. Both conventions, on the same files:

.. list-table::
   :header-rows: 1
   :widths: 30 16 16 16

   * - Detector
     - Lenient
     - Strict
     - Concession
   * - **chardet 7.8.0 (mypyc)**
     - **99.7%**
     - **88.2%**
     - +11.5pp
   * - charset-normalizer 3.5.3 (mypyc)
     - 85.8%
     - 78.4%
     - +7.4pp
   * - cchardet 3.2.0
     - 59.8%
     - 53.1%
     - +6.7pp

"Concession" is the share of files a detector wins only under lenient
rules. **chardet benefits from lenient scoring more than the others
do** --- 360 files, against charset-normalizer's 233. Our lead survives
the stricter convention but narrows from +13.9pp to +9.9pp.

The largest groups are a subset reported under its Windows code page
(56 ``iso-8859-1`` -> ``windows-1252``, 40 ``iso-8859-9`` ->
``windows-1254``, 37 ``euc-kr`` -> ``cp949``, 31 ``ascii`` ->
``windows-1252``, 24 ``iso-8859-15`` -> ``windows-1252``), followed by
DOS code pages that decode the file to the same text (24 ``cp850`` ->
``cp437``).

This is a deliberate design position, not a scoring convenience: **when
two encodings can both decode the observed bytes, returning the larger
superset is the correct answer.** Detection examines at most the first
200 KB of a file (``max_bytes``). A byte past that window can require
the superset --- a C1 curly quote in what looked like ISO-8859-1, an
extension character in what looked like EUC-KR --- and if it does, the
subset answer garbles or breaks the eventual ``.decode()`` while the
superset reads it correctly: a true superset decodes everything the
subset does, identically. Erring toward the superset is the safer choice
under partial evidence. The web platform reached the same conclusion
for the same reason: the WHATWG/W3C Encoding Standard requires
browsers to decode content labelled ``ascii`` or ``iso-8859-1`` as
``windows-1252``.

Nor does the strict column measure a detection weakness. The gap it
shows is the output convention itself: run with superset remapping
disabled (``prefer_superset=False``), chardet scores **92.4% strict**
(2898/3137) --- ahead of charset-normalizer's 78.4% --- while giving up
12 files of lenient accuracy (3128 of 3137 to 3116). Exact subset
names are available to callers who want them; the tables on this page
use superset output because we consider it the right answer to ship,
and ``prefer_superset=True`` will become the default in chardet 8.0.

The strict column is published for comparability --- other detectors
report exact-match numbers --- and so the convention behind our
headline figure is visible rather than baked in, not because we
consider the two conventions equally good.

Speed
-----

.. list-table::
   :header-rows: 1
   :widths: 26 10 10 10 10 10 10

   * - Detector
     - Files/s
     - Mean
     - Median
     - p90
     - p95
     - p99
   * - **chardet 7.8.0 (mypyc)**
     - 4,183
     - 0.24ms
     - 0.13ms
     - 0.47ms
     - **0.65ms**
     - 1.65ms
   * - cchardet 3.2.0
     - **4,553**
     - **0.22ms**
     - **0.04ms**
     - 0.63ms
     - 0.93ms
     - 1.87ms
   * - charset-normalizer 3.5.3 (mypyc)
     - 4,256
     - 0.23ms
     - 0.16ms
     - 0.47ms
     - 0.73ms
     - **1.25ms**
   * - chardet 6.0.0
     - 9
     - 105.34ms
     - 4.27ms
     - 258.17ms
     - 516.16ms
     - 1663.38ms

With mypyc and the Cython scoring kernel, chardet is **433x faster**
than chardet 6.0.0 at the mean. Unlike the rest of this table, that
ratio is measured with five interleaved rounds timing both detectors
back to back in one session, and 433x is the median of the five: the
per-round ratios spanned 423--442x while absolute timings drifted a few
percent with machine temperature. A ratio derived from this table's
cells instead would inherit that drift on top of the spread, which is
why earlier editions of this page quoted anywhere from 279x to 359x for
earlier code. Treat it as a four-hundred-fold speedup, not as a
three-significant-figure measurement. The five rounds are from November;
chardet's mean has not changed since.

chardet and charset-normalizer 3.5.3 are level on total time. In seven
interleaved rounds charset-normalizer took between 0.98 and 1.00 times
as long as chardet. chardet has the lower median (0.13ms vs 0.16ms) and
p95 (0.65ms vs 0.73ms), the two tie at p90, and charset-normalizer has
the lower p99 (1.25ms vs 1.65ms). chardet's worst case is 4.1x lower
(7.1ms vs 29.3ms). Earlier editions of this page said chardet was 1.5x
faster. That was true of charset-normalizer 3.5.2, and in the same seven
rounds it still is; 3.5.3 closed the gap.

cchardet 3.2.0 has about 9% higher aggregate throughput (4,553 vs
4,183 files/s) and much the lower median (0.04ms vs 0.13ms); chardet
has the better tail from p90 up (p99 1.65ms vs 1.87ms) and a worst case
3.2x lower (7.1ms vs 22.5ms). cchardet detects 39.9pp fewer
files correctly, and reports no language at all.

Relative orderings can shift with microarchitecture, so the repo carries
a manually-triggered ``benchmark-x86`` workflow that reruns the
chardet/charset-normalizer comparison interleaved on a GitHub x86_64
runner. The figures we have from it (Intel Xeon Platinum 8573C, three
rounds within 1%) are from August 2026, before the speedup in
charset-normalizer 3.5.3: chardet at
0.72ms mean, 0.26ms median, and 1.97ms p95 against charset-normalizer's
0.79ms, 0.55ms, and 2.52ms. charset-normalizer's own CI, on its own
corpus, reports the tail percentiles closer than that; corpus
composition moves tails more than instruction sets do.

Latency by Script Family
------------------------

Legacy CJK multi-byte encodings (Big5, GB, EUC, Shift_JIS, ISO-2022,
Johab) need structural probing and statistical scoring across many
candidate models, and that remains chardet's most expensive path ---
though 7.5.0's upper-bound pruning cut that tail roughly in half.
Splitting the same measurements:

.. list-table::
   :header-rows: 1
   :widths: 26 11 8 11 11 11 11

   * - Detector
     - Group
     - Files
     - Median
     - p95
     - p99
     - Max
   * - **chardet 7.8.0**
     - **CJK**
     - 230
     - **0.13ms**
     - 1.11ms
     - 3.78ms
     - 7.07ms
   * - **chardet 7.8.0**
     - **non-CJK**
     - 2,907
     - **0.13ms**
     - **0.63ms**
     - 1.51ms
     - **6.79ms**
   * - charset-normalizer 3.5.3
     - CJK
     - 230
     - 0.18ms
     - **0.86ms**
     - **1.46ms**
     - **2.03ms**
   * - charset-normalizer 3.5.3
     - non-CJK
     - 2,907
     - 0.16ms
     - 0.73ms
     - **1.22ms**
     - 29.26ms

chardet has the lower median in both groups (0.13ms vs 0.18ms on CJK,
0.13ms vs 0.16ms elsewhere), because escape sequences and clear
multi-byte structure resolve immediately. Outside CJK, which is 93% of
the suite, it also leads at p95 (0.63ms vs 0.73ms) and trails at p99
(1.51ms vs 1.22ms). charset-normalizer owns the CJK tail from p95 up:
0.86ms vs 1.11ms at p95, and 1.46ms against chardet's 3.78ms at p99.

The stakes stay bounded in absolute terms: chardet's slowest CJK
file completes in under 8ms, and its worst case overall is 4.1x lower
than charset-normalizer's (7.1ms vs 29.3ms).

Percentiles over a mixed corpus are sensitive to how much CJK it
contains: this suite is 7.3% CJK (230/3,137), so a CJK-heavier corpus
shifts chardet's aggregate p95/p99 upward --- by milliseconds, not
orders of magnitude.

``UTF-8``/``UTF-16``/``UTF-32`` count as non-CJK here even when the text
is Chinese, Japanese, or Korean, because they are resolved by BOM or
byte-pattern checks and never reach the disambiguation path.

Large Inputs
------------

Everything above uses the default examination window (``max_bytes``,
200 KB). This section measures the other extreme:
``detect(data, max_bytes=len(data))`` on single-encoding buffers up to
272 MiB, the size charset-normalizer's README uses for its large-content
comparison.

chardet splits its work into two tiers (ADR-0006 in the repo records the
design). **Exhaustive checks** --- BOM, magic numbers, UTF-8 structural
validation, ASCII, binary detection, and escape-sequence presence --- are
exact over every byte of the window, running at C-library scan speed.
**Evidence caps** bound what the remaining stages read: candidate
filtering, structural probing, and rank corrections converge on the
first 256 KiB (262,144 bytes); statistical scoring on the first 16 KiB,
or on 16 KiB of later text when those are pure ASCII and it has enough
different characters; language detection on the first 2 KiB. The caps are convergence bounds,
not correctness bounds --- more bytes were not changing those answers
--- and they sit above the default window, so nothing on the rest of
this page depends on them. One rank correction is switched off rather
than converged: the decode-safety flip, which reasons about the
caller's whole input, stands down when the window exceeds the cap. One
verdict is held exact past the cap regardless: the encoding returned
decodes the whole window. After the bounded stages settle, the winner
is decoded over the window, and when it fails the next candidate that
decodes takes its place, so legacy single-byte and CJK buffers past the
cap pay one C-speed decode of the window on top of the exhaustive
scans. That walk stops at the first candidate that decodes, so a
``detect_all`` ranking past the cap is exact down to its winner and
unverified below it. The one exception is the ``no_match_encoding``
sentinel at confidence 0.10, returned when no candidate survives the
pipeline (and replaced by ``encoding=None`` when the sentinel itself is
excluded by the encoding filters).

The practical consequence: the UTF-8 verdict is *validated*, not
sampled. chardet never reports ``utf-8`` for data that is not valid
UTF-8 through the entire window it was given, which costs one C-speed
decode pass on genuinely large UTF-8 input. charset-normalizer samples
chunks, which is faster on that one column and blind on every other:

.. list-table::
   :header-rows: 1
   :widths: 16 12 24 24

   * - Input
     - Size
     - chardet 7.8.0 (mypyc)
     - charset-normalizer 3.5.3
   * - utf-8
     - 1 MiB
     - 1.0ms
     - **0.4ms**
   * - utf-8
     - 32 MiB
     - 27.4ms
     - **9.3ms**
   * - utf-8
     - 272 MiB
     - 232.1ms
     - **78.4ms**
   * - cp1252
     - 1 MiB
     - **9.0ms**
     - 33.3ms :sup:`*`
   * - cp1252
     - 32 MiB
     - **31.8ms**
     - 921.2ms :sup:`*`
   * - cp1252
     - 272 MiB
     - **207.4ms**
     - 7,693.8ms :sup:`*`
   * - shift_jis
     - 1 MiB
     - **7.8ms**
     - 10.6ms
   * - shift_jis
     - 32 MiB
     - **63.9ms**
     - 331.0ms
   * - shift_jis
     - 272 MiB
     - **499.7ms**
     - 2,698.3ms
   * - ascii (base64) :sup:`†`
     - 1 MiB
     - 1.8ms
     - **0.1ms**
   * - ascii (base64) :sup:`†`
     - 32 MiB
     - 22.0ms
     - **1.5ms**
   * - ascii (base64) :sup:`†`
     - 272 MiB
     - 184.3ms
     - **12.9ms**

:sup:`*` misdetected: charset-normalizer returned ``windows-1250`` at
every size for French Windows-1252 text.

:sup:`†` worst case, not a codec: ASCII text in line-wrapped base64, as
in PEM certificates and MIME attachments. Every ``+`` looks like the
start of a UTF-7 sequence, so chardet's escape-sequence check has the
most to reject. Both detectors report ``ascii``.

Median of five interleaved rounds (each round times both detectors back
to back --- thermal drift makes separate blocks incomparable), compiled
wheel, ``charset_normalizer.detect()`` compatibility API. Buffers repeat
a single line or sentence, so this measures the scan machinery, not
model quality.

The columns split by what each detector has to prove. charset-normalizer
wins wherever a cheap structural answer settles the file: about 3x on
large valid UTF-8, and about 14x on base64, where chardet validates ASCII
and scans for escape-shift evidence over the whole window while
charset-normalizer samples chunks. Both are the sampling-versus-exactness
trade, taken knowingly.

Where the answer needs actual statistics --- legacy single-byte and
legacy CJK, the encodings a detector exists for --- chardet is **5x to
37x faster** at 32 MiB and above, and charset-normalizer misidentifies
the cp1252 buffers at every size. The asymmetry has one cause: sampling
costs charset-normalizer its short-circuits, so it keeps probing
candidate encodings over chunks spread through a large buffer, while
chardet's non-UTF-8 path drops to bounded evidence as soon as its
C-speed exhaustive scans have ruled out the fast answers.

At 272 MiB the pure-Python wheel lands within about 11% of the compiled
one (0.18s to 0.56s): past the exhaustive scans and the winner's decode,
what is left is bounded, so compilation saves a fixed amount per call.
That amount is 16 to 57ms on the two legacy encodings, which is most of
the time at 1 MiB and very little of it at 272 MiB.

Reproduce with ``python scripts/benchmark_large_inputs.py`` (see its
docstring for the compiled-wheel invocation).

Memory
------

.. list-table::
   :header-rows: 1
   :widths: 30 15 15 15 15

   * - Detector
     - Import Time
     - Import Memory
     - Peak Memory
     - RSS
   * - **chardet 7.8.0**
     - 8.0ms
     - 1.4 MiB :sup:`*`
     - **28.6 MiB**
     - **160.2 MiB**
   * - charset-normalizer 3.5.3
     - 3.9ms
     - 2.0 MiB
     - 71.0 MiB
     - 255.3 MiB
   * - cchardet 3.2.0
     - **1.9ms**
     - **503 KiB**
     - 64.5 MiB
     - 186.6 MiB

:sup:`*` chardet 7.x loads its model tables lazily --- they are not
read until the first ``detect()`` call, so ``import chardet`` costs
about 1 MiB. The full model cost appears in Peak Memory instead.

chardet uses **2.5x less peak memory** than charset-normalizer 3.5.3,
**2.3x less** than cchardet 3.2.0, and has the **lowest RSS of every
detector measured**. Since 7.5.0 decompresses its models incrementally,
its 28.6 MiB peak is the smallest on the table. (cchardet 2.2.1 used to
report a near-zero traced peak because its C allocations were invisible
to ``tracemalloc``; 3.2.0's are visible.)

Read the table knowing the two APIs do different amounts of work:
charset-normalizer's result carries the decoded text (retaining the
``str`` is part of its design), while chardet returns only the
encoding name.  A caller who needs the text pays chardet's numbers
plus one ``bytes.decode`` afterward; charset-normalizer's numbers
include it.

chardet 6.0.0 is omitted from this table: its memory benchmark
instruments every ``detect()`` call with ``tracemalloc``, and at 105ms
per file on the current suite that run does not complete in reasonable
time. Its speed and accuracy appear in `Historical Performance`_.

Memory per Detection
--------------------

The table above measures the whole process. This one measures a single
``detect()`` call: peak CPython allocations during the call, above what
was already resident when it started. It answers a different question ---
not "how much does the library cost to load" but "how much does one more
concurrent detection cost".

.. list-table::
   :header-rows: 1
   :widths: 26 12 12 12 12 12

   * - Detector
     - Mean
     - Median
     - p90
     - p95
     - p99
   * - **chardet 7.8.0**
     - 517 KiB
     - 545 KiB
     - 595 KiB
     - 645 KiB
     - 917 KiB
   * - charset-normalizer 3.5.3
     - 131 KiB
     - 57 KiB
     - 184 KiB
     - 279 KiB
     - 788 KiB
   * - cchardet 3.2.0
     - 66 KiB
     - 9 KiB
     - 93 KiB
     - 190 KiB
     - 602 KiB

**charset-normalizer and cchardet allocate less per call than chardet
at typical sizes** --- 57 KiB and 9 KiB at the median against chardet's
545 KiB. chardet's per-call cost is flat instead: it varies by 68% from
median to p99 (545 -> 917 KiB), while charset-normalizer's grows 14x
(57 -> 788 KiB) and cchardet's 68x (9 -> 602 KiB). Neither reaches
chardet's p99, though charset-normalizer comes within 15% of it. So
chardet trades a higher floor for a predictable ceiling, which is the
better shape for sizing a worker pool; the others are the better fit
when most inputs are small and peak footprint per call matters more
than its variance.

One-time lazy initialization is absorbed by a warmup call before the
distribution is measured (a ~23 MiB peak for chardet — the model load
visible in the table above), so every sample here is a steady-state
call.  The maximum is still excluded from the table because it
describes the single largest input file rather than typical calls:
1.5 MiB for chardet, but 63.9 MiB for both charset-normalizer and
cchardet 3.2.0, whose per-call footprints grow with input size.

Reproduce with ``python scripts/compare_detectors.py --memory --cn
--cchardet --mypyc``.

Language Detection
------------------

.. list-table::
   :header-rows: 1
   :widths: 30 20 20

   * - Detector
     - Correct
     - Accuracy
   * - **chardet 7.8.0**
     - **2913/3129**
     - **93.1%**
   * - charset-normalizer 3.5.3
     - 1715/3129
     - 54.8%
   * - chardet 6.0.0
     - 1210/3129
     - 38.7%
   * - cchardet 3.2.0
     - 0/3129
     - 0.0%

chardet detects language with **93.1% accuracy** --- +38.3pp vs
charset-normalizer 3.5.3 and +54.4pp vs chardet 6.0.0. cchardet 3.2.0 does
not report language. The denominator excludes binary files, which have
no language to detect.

Accuracy on charset-normalizer's Test Set
------------------------------------------

charset-normalizer maintains its own test dataset at
`char-dataset <https://github.com/Ousret/char-dataset>`_. 469 of those
files also exist in the chardet test suite (matched by content hash),
so we can compare both detectors on charset-normalizer's own ground
truth. We filed
`an issue <https://github.com/Ousret/char-dataset/issues/1>`_ about
the 5 files we excluded (4 ambiguous Cyrillic files and 1 corrupted
Vietnamese file) and 2 we relabeled (UTF-8-SIG, not UTF-8).  The
outcome: the corrupted Vietnamese file was fixed upstream, the
ambiguous Cyrillic files stay by design (charset-normalizer scores
itself on whether the label appears anywhere in its candidate list, so
an unverifiable label costs it nothing, but that also makes them
unusable as top-answer ground truth, so we keep them excluded), and
the UTF-8-SIG relabels are a standing convention difference:
charset-normalizer holds that a signature does not make a different
encoding and reports ``utf-8`` plus a BOM property, while we report
the distinct Python codec, because the two decode differently.

.. list-table::
   :header-rows: 1
   :widths: 35 15 15 15

   * - Detector
     - Correct
     - Encoding Accuracy
     - Language Accuracy
   * - **chardet 7.8.0 (mypyc)**
     - **469/469**
     - **100.0%**
     - **94.8%**
   * - charset-normalizer 3.5.3 (mypyc)
     - 452/469
     - 96.4%
     - 86.8%

chardet is **+3.6pp more accurate** than charset-normalizer 3.5.3 on
charset-normalizer's own test data --- every file in the subset ---
and **+8.0pp** on language detection.

Under strict scoring the result appears to reverse: on these same
files charset-normalizer scores **89.8%** against chardet's **85.3%**.
This subset is dense in exactly the encodings where we deliberately
emit the Windows superset (33 ``euc-kr`` -> ``cp949``, 8 ``ascii`` ->
``windows-1252``, 6 ``iso-8859-9`` -> ``windows-1254``), so it concedes
14.7pp to leniency against charset-normalizer's 6.6pp. The reversal
measures the output convention, not detection quality: with superset
remapping disabled, chardet scores **94.7% strict on this same
subset** --- ahead of charset-normalizer's 89.8% --- while losing two
files of lenient accuracy. We emit the superset anyway because, as argued under
`Strict (Exact-Match) Scoring`_, it is the correct answer when only a
prefix of the file has been examined. Whichever convention you prefer,
it should be applied to both detectors --- which is the point of
publishing both columns.

For the record, the two corpora are not independent: as of
char-dataset's Vietnamese fix, 463 of its 472 files (98%) are
byte-identical to files in the chardet test suite, and the encoding
labels agree on 437 of them. The disagreements are mostly the same
superset question resolved the other way (17 files we label
``iso8859-8`` and they label ``cp1255``).

You can reproduce these numbers with
``python scripts/compare_detectors.py --cn-dataset --cn --mypyc``.

Thread Safety
-------------

:func:`chardet.detect` and :func:`chardet.detect_all` are fully thread-safe.
Each call carries its own state; what threads share is read-only tables
and caches that are filled idempotently. Thread safety adds no
measurable overhead (< 0.1%).

On free-threaded Python (GIL disabled), detection scales with threads.
Standard GIL Python shows no scaling --- the GIL serializes threads.
Benchmarked with 3,137 files, ``encoding_era=ALL``:

.. list-table::
   :header-rows: 1
   :widths: 14 14 14 14 14

   * - Python
     - 1 thread
     - 2 threads
     - 4 threads
     - 8 threads
   * - 3.13 (pure)
     - 2,030ms
     - 2,040ms
     - 2,040ms
     - 2,160ms
   * - 3.13 (compiled)
     - 720ms
     - 740ms
     - 740ms
     - 760ms
   * - 3.13t (pure)
     - 2,360ms
     - 1,390ms (1.7x)
     - 860ms (2.7x)
     - 700ms (3.4x)
   * - 3.14 (pure)
     - 2,040ms
     - 2,130ms
     - 2,130ms
     - 2,050ms
   * - 3.14 (compiled)
     - 760ms
     - 770ms
     - 780ms
     - 770ms
   * - 3.14t (pure)
     - 2,060ms
     - 1,100ms (1.9x)
     - 600ms (3.4x)
     - 370ms (5.6x)
   * - **3.14t (compiled)**
     - 860ms
     - 490ms (1.8x)
     - 310ms (2.8x)
     - 360ms (2.4x)
   * - 3.15 (pure)
     - 2,060ms
     - 2,050ms
     - 2,040ms
     - 2,050ms
   * - 3.15 (compiled)
     - 760ms
     - 760ms
     - 770ms
     - 770ms
   * - 3.15t (pure)
     - 2,310ms
     - 1,230ms (1.9x)
     - 670ms (3.4x)
     - 400ms (5.8x)
   * - **3.15t (compiled)**
     - 820ms
     - 480ms (1.7x)
     - **300ms (2.7x)**
     - 350ms (2.3x)

**The free-threaded compiled builds at four threads are the fastest
configurations measured**: 300ms on 3.15t and 310ms on 3.14t for the
whole suite, about 10,000 files/s. Eight threads are slower than four
there, because the suite is small enough that scheduling costs catch up
with the remaining parallelism. The pure-Python build keeps scaling to
eight threads, where 3.14t and 3.15t finish the suite in 370--400ms,
faster than any single-threaded compiled run.

Scaling here depends on the Cython kernel declaring itself safe without
the GIL. An extension that does not is enough to make CPython re-enable
the GIL for the whole process on import, with a ``RuntimeWarning``, at
which point these rows flatten completely --- 3.14t measured
1.13/1.16/1.17/1.18s before the declaration was added, worse than
shipping no kernel at all. The declaration is accurate rather than a
silencer: the kernel's functions read their arguments, touch no shared
mutable state, and return a value.

The 3.13t compiled row is absent because that build cannot be produced:
the compiled toolchain only supports free-threaded CPython from 3.14t
onward (mypyc's free-threaded runtime calls
``_PyObject_XDecRefDelayed``, which CPython provides from 3.14t, and the
build dependencies' own extensions refuse 3.13t), so compiling for
3.13t fails outright. Prebuilt compiled wheels are published for 3.14t
and 3.15t on Linux and macOS and not for 3.13t, so ``pip install
chardet`` on 3.13t installs the pure-Python wheel.

Individual :class:`~chardet.UniversalDetector` instances are not thread-safe.
Create one instance per thread when using the streaming API.

Optional Compiled Builds
------------------------

Prebuilt compiled wheels are published to PyPI for CPython on Linux,
macOS, and Windows. A regular ``pip install chardet`` will pick them up
automatically --- no extra flags needed.

Two compilers are involved. `mypyc <https://mypyc.readthedocs.io>`_
compiles fifteen modules --- thirteen pipeline stages plus the model
loader and its format reader; the published Windows wheels compile
fourteen and leave the model loader interpreted --- and
`Cython <https://cython.org>`_ compiles one more: ``_kernel.py``,
holding the bigram scoring loop that
is about a third of compiled runtime. Both read the same ``.py``
sources --- ``_kernel.pxd`` supplies C types at build time and ships
nothing --- so PyPy and pure-Python wheels run the same code
interpreted. A few modules check which build they are in and take the
path that suits it: ``models`` selects its scoring path, and the
UTF-16/32 stage counts null bytes with C-level byte searches when
interpreted but keeps its loops when compiled, where mypyc runs them
natively.

.. list-table::
   :header-rows: 1
   :widths: 30 20 20

   * - Build
     - Files/s
     - Speedup
   * - Pure Python
     - 1,548
     - baseline
   * - mypyc + Cython kernel
     - 4,183
     - **2.7x**

Both rows are the CPython 3.14 measurements from the cross-version table
below. The ratio was 4.5x before this release. It fell because the
interpreted build got faster, not because the compiled one got slower.
Both gained, and the interpreted one gained more (771 to 1,548 files/s,
against 3,494 to 4,183): on CPython 3.12 and later its dot products and
pruning bounds now go through ``math.sumprod``, on every version it
counts byte pairs in C, and the validity and UTF-16/32 stages do less of
their work in Python-level loops.

Pure-Python wheels are always available for PyPy and platforms without
prebuilt binaries, and cost nothing relative to earlier releases: the
compiled kernel is the only consumer of the packed layout it introduces,
so an interpreted install takes the path it always did.

Historical Performance
----------------------

Accuracy and speed of every Python 3-compatible chardet release and its
temporary Python-3-compatible fork `charade <https://pypi.org/project/charade/>`_, measured in
one session on the same 3,137-file test suite with the same equivalence
rules, one detector at a time. Pure Python on CPython 3.14 for versions
before 7.0; compiled for 7.0+, matching what ``pip install chardet``
delivers. Language column shows "---" for versions that did not support
language detection.

The rows through 7.7.0 were measured in November 2026 and the 7.8.0 row
in December. Every row uses the current suite and the current
scoring rules, so the table is **not** comparable to the same table in
earlier editions of these docs, and the 7.x rows sit lower than the
figures those releases were published with. The scoring rules no longer
count a Windows code page as correct for ISO-8859-2, -5, -6 or -7 text,
because those pages are lookalikes and not supersets, and the releases
through 7.7.0 reported such files that way: 112 of the 120 files 7.7.0
misses here are that one change. The rewritten test files matter much
less; 8 of the 120 are in files that changed since 7.7.0. On the suite
and rules of its own release day, 7.7.0 scored 99.7% (3130/3138).

.. list-table::
   :header-rows: 1
   :widths: 22 10 12 10 10 10

   * - Version
     - Date
     - Correct
     - Accuracy
     - Files/s
     - Language
   * - charade 1.0.0
     - 2012-12
     - 909/3137
     - 29.0%
     - 47
     - ---
   * - charade 1.0.1
     - 2012-12
     - 907/3137
     - 28.9%
     - 48
     - ---
   * - charade 1.0.3
     - 2013-01
     - 1283/3137
     - 40.9%
     - 56
     - ---
   * - chardet 2.2.1
     - 2013-12
     - 1284/3137
     - 40.9%
     - 56
     - ---
   * - chardet 2.3.0
     - 2014-10
     - 1437/3137
     - 45.8%
     - 56
     - ---
   * - chardet 3.0.4
     - 2017-06
     - 1585/3137
     - 50.5%
     - 68
     - 15.1%
   * - chardet 4.0.0
     - 2020-12
     - 1585/3137
     - 50.5%
     - 79
     - 15.6%
   * - chardet 5.0.0
     - 2022-06
     - 1955/3137
     - 62.3%
     - 75
     - 15.7%
   * - chardet 5.2.0
     - 2023-08
     - 1986/3137
     - 63.3%
     - 72
     - 15.5%
   * - chardet 6.0.0
     - 2026-02
     - 2551/3137
     - 81.3%
     - 9
     - 38.7%
   * - chardet 7.0.1 (mypyc)
     - 2026-03
     - 2910/3137
     - 92.8%
     - 771
     - 88.8%
   * - chardet 7.2.0 (mypyc)
     - 2026-03
     - 2907/3137
     - 92.7%
     - 775
     - 89.1%
   * - chardet 7.3.0 (mypyc)
     - 2026-03
     - 2917/3137
     - 93.0%
     - 909
     - 89.5%
   * - chardet 7.4.3 (mypyc)
     - 2026-04
     - 2946/3137
     - 93.9%
     - 862
     - 90.2%
   * - chardet 7.5.0 (mypyc)
     - 2026-08
     - 2947/3137
     - 93.9%
     - 2,267
     - 90.2%
   * - chardet 7.5.1 (mypyc)
     - 2026-08
     - 2953/3137
     - 94.1%
     - 2,265
     - 90.2%
   * - chardet 7.6.0 (compiled)
     - 2026-08
     - 3013/3137
     - 96.0%
     - 3,063
     - 91.8%
   * - chardet 7.7.0 (compiled)
     - 2026-10
     - 3017/3137
     - 96.2%
     - 3,509
     - 93.1%
   * - **chardet 7.8.0 (compiled)**
     - 2026-12
     - **3128/3137**
     - **99.7%**
     - **4,183**
     - **93.1%**

chardet 3.0.1--3.0.4 had identical accuracy and speed; only 3.0.4 is
shown. chardet 5.1.0--5.2.0 were likewise identical. chardet 7.1.0 and
7.2.0 had identical accuracy; only 7.2.0 is shown. chardet 7.4.0--7.4.2
matched 7.4.3 when they were last measured, so only 7.4.3 is shown ---
7.4.0 is no longer installable from PyPI and was re-released as
7.4.0.post2. charade 1.0.2 could not be installed on Python 3.14.
chardet 3.0.0 crashed on Python 3.14 and is omitted.

Performance Across Python Versions
-----------------------------------

Benchmarked chardet 7.8.0 across all supported Python versions
(macOS aarch64, 3,137 files, ``encoding_era=ALL``). CPython versions
install compiled wheels automatically; PyPy receives the pure-Python
wheel. Encoding accuracy is identical on every interpreter and both
builds (99.7%), and language accuracy is 93.1% everywhere except PyPy,
where two files of 3,129 land on a different label because the
weighted-cosine ties resolve differently in its floating point; only
speed varies.

.. list-table::
   :header-rows: 1
   :widths: 16 8 10 10 10 10 10 10

   * - Python
     - Wheel
     - Total
     - Files/s
     - Mean
     - Median
     - p90
     - p95
   * - CPython 3.10
     - mypyc
     - 871ms
     - 3,602
     - 0.28ms
     - 0.20ms
     - 0.48ms
     - 0.64ms
   * - CPython 3.10
     - pure
     - 3,900ms
     - 804
     - 1.24ms
     - 0.51ms
     - 3.13ms
     - 4.23ms
   * - CPython 3.11
     - mypyc
     - 887ms
     - 3,537
     - 0.28ms
     - 0.20ms
     - 0.48ms
     - 0.65ms
   * - CPython 3.11
     - pure
     - 3,416ms
     - 918
     - 1.09ms
     - 0.47ms
     - 2.72ms
     - 3.64ms
   * - CPython 3.12
     - mypyc
     - 705ms
     - 4,450
     - 0.22ms
     - 0.13ms
     - 0.42ms
     - 0.60ms
   * - CPython 3.12
     - pure
     - 1,933ms
     - 1,623
     - 0.62ms
     - 0.28ms
     - 1.38ms
     - 1.95ms
   * - **CPython 3.13**
     - **mypyc**
     - **697ms**
     - **4,501**
     - **0.22ms**
     - **0.13ms**
     - **0.43ms**
     - **0.61ms**
   * - CPython 3.13
     - pure
     - 2,016ms
     - 1,556
     - 0.64ms
     - 0.29ms
     - 1.41ms
     - 2.07ms
   * - CPython 3.14
     - mypyc
     - 750ms
     - 4,183
     - 0.24ms
     - 0.13ms
     - 0.47ms
     - 0.65ms
   * - CPython 3.14
     - pure
     - 2,027ms
     - 1,548
     - 0.65ms
     - 0.29ms
     - 1.48ms
     - 2.10ms
   * - CPython 3.15
     - mypyc
     - 744ms
     - 4,216
     - 0.24ms
     - 0.13ms
     - 0.47ms
     - 0.65ms
   * - CPython 3.15
     - pure
     - 2,047ms
     - 1,532
     - 0.65ms
     - 0.30ms
     - 1.45ms
     - 2.10ms
   * - PyPy 3.10
     - pure
     - 2,039ms
     - 1,538
     - 0.65ms
     - 0.20ms
     - 1.28ms
     - 2.09ms
   * - PyPy 3.11
     - pure
     - 1,961ms
     - 1,600
     - 0.63ms
     - 0.20ms
     - 1.17ms
     - 2.01ms

**CPython 3.13 compiled is the fastest combination** at 4,501 files/s,
with 3.12 about 1% behind, 3.15 6% behind, and 3.14 7% behind.
Compilation is worth 2.7--2.9x on CPython 3.12 and later, and 3.9--4.5x
on 3.10 and 3.11. The split is ``math.sumprod``: the interpreted build
scores through it where it exists, which is 3.12 onward, and that puts
interpreted 3.12--3.15 at 1,532--1,623 files/s against 804--918 on the
two older versions.

CPython 3.15 (3.15.0rc1) needs no changes: both compilers build against it and
accuracy is identical.

PyPy runs the pure-Python wheel about as fast as interpreted CPython
3.12 and later: 1,538--1,600 files/s against 1,532--1,623. Its median is
lower (0.20ms against 0.28--0.30ms), because the JIT does well on
ordinary files. It gives that back on rare and large ones, where it
never warms up: PyPy's p99 is 7.1--7.5ms, against 4.6--4.9ms for
interpreted CPython 3.12+ and 1.4--1.7ms for compiled CPython.
