Frequently Asked Questions
==========================

Why does detect() return None for encoding?
--------------------------------------------

chardet returns ``None`` when the data appears to be binary rather than
text: when more than about 1% of the bytes are control characters, or
when a known binary file signature is found, in which case ``mime_type``
names the format. Sparse nulls in otherwise ASCII text are tolerated,
as in ``find -print0`` output.

.. code-block:: python

   result = chardet.detect(b"\x00\x01\x02\x03")
   # {'encoding': None, 'confidence': 0.95, 'language': None, 'mime_type': 'application/octet-stream'}

How do I increase accuracy?
----------------------------

- **Provide more data.** The default limit of 200,000 bytes is generous
  and most detections converge well within that.  The name returned always
  decodes the bytes examined, and 200 KB is enough to identify the encoding
  of a real document.  If you are passing very
  short strings (under a few hundred bytes), providing more data may help.
- **Restrict the encoding era.** By default, chardet considers all
  supported encodings. If you know your data only uses modern web
  encodings, pass ``encoding_era=EncodingEra.MODERN_WEB`` to narrow the
  candidate set and reduce false positives.
- **Use detect_all().** If the top result is wrong, the correct encoding
  may be the second candidate. :func:`chardet.detect_all` returns all
  candidates ranked by confidence.
- **Use encoding filters.** If you know exactly which encodings are
  possible, pass ``include_encodings`` to restrict the candidate set.
  Alternatively, use ``exclude_encodings`` to remove known false positives.
- **Pass prefer_superset=True when decoding.** It reports ASCII,
  ISO-8859-1, ISO-8859-9, TIS-620 and EUC-KR results under the Windows
  superset browsers decode them as.  The superset reads the same text and
  also the characters the subset lacks, such as curly quotes.  The
  default (``False``) skips the renaming and reports the detected
  encoding under its own name --- note it is not a promise of the
  *smallest* matching encoding, since detection may natively choose a
  superset that fits the data better.  ``prefer_superset=True`` will
  become the default in chardet 8.0.

How is chardet different from charset-normalizer?
--------------------------------------------------

`charset-normalizer <https://github.com/jawah/charset_normalizer>`_ is
an alternative encoding detector.  The design difference comes first,
because the numbers follow from it: charset-normalizer decodes
candidate encodings and scores the decoded text for "mess" and
coherence, with no trained models.  chardet scores raw bytes against
per-language bigram models inside a staged pipeline (structure,
validity, statistics).  Each choice has a cost the other avoids:
chardet's compiled wheel is about 1 MB (665 KB pure), and the bigram
models are 576 KB of that, so they are most of the pure wheel and
about half of the compiled one, against charset-normalizer's roughly
250 KB, and
chardet improves by retraining where charset-normalizer improves by
refining heuristics.
Credit where due on packaging: charset-normalizer proved the
compiled-wheel pattern for this problem space, shipping optional
mypyc-compiled wheels with a pure-Python fallback in 2022, years
before chardet 7 took the same approach.  They have since replaced
mypyc entirely with Cython, and the speed they recovered with that
switch is what prompted chardet's own Cython experiments; chardet now
compiles fifteen modules with mypyc and one scoring kernel with
Cython.

The measured differences:

- **Accuracy:** chardet achieves 99.7% vs charset-normalizer's 85.8% on
  the same test suite --- 89.9% for charset-normalizer once the
  BOM-less utf-7 files it documents as out of scope are set aside (see
  :doc:`performance`).
- **Speed:** the two are level in aggregate (4,183 vs 4,256 files/s for
  charset-normalizer 3.5.3). chardet has the lower median (0.13 vs
  0.16ms) and p95 (0.65 vs 0.73ms), and a worst case 4.1x lower (7.1 vs
  29.3ms). charset-normalizer has the lower p99 (1.25 vs 1.65ms), most
  of all on legacy CJK, where it is 1.46ms against our 3.78ms. chardet
  was 1.5x faster than charset-normalizer 3.5.2. See :doc:`performance`.
- **Accuracy convention:** our 99.7% credits supersets (Windows-1252 for
  ISO-8859-1); scored on exact matches only it is 88.2% against
  charset-normalizer's 78.4%. Both columns are published, but we
  consider the superset the correct answer: it reads the subset's text
  the same way and also the characters the subset lacks.  That is the
  reasoning behind the WHATWG/W3C Encoding
  Standard's rule that browsers decode ``ascii`` and ``iso-8859-1``
  content as ``windows-1252``. The strict gap is the convention, not
  the detector: with superset remapping disabled
  (``prefer_superset=False``) chardet scores 92.4% strict, still ahead
  of charset-normalizer. See :doc:`performance`.
- **Memory:** chardet uses 2.5x less peak memory (28.6 vs 71.0 MiB) and
  1.6x less RSS. Per ``detect()`` call the ordering reverses ---
  charset-normalizer allocates 57 KiB at the median against chardet's
  545 KiB, but its p99 grows 14x to 788 KiB while chardet's rises to
  917 KiB. See :doc:`performance` for the full distribution.
- **Language detection:** chardet detects language with 93.1% accuracy vs
  charset-normalizer's 54.8%.
- **Binary files and MIME types:** both detectors decline binary input
  (``encoding=None``), but chardet also identifies *what* the file is:
  every result carries a ``mime_type``, matched against 80+ magic-number
  signatures for images, audio/video, archives, documents, executables,
  and fonts, plus ``text/html``, ``text/xml``, ``text/css``, and
  ``text/x-python`` for markup (see :doc:`supported-mime-types`).  charset-normalizer offers
  ``is_binary()``, a yes/no answer with no type identification.

How is chardet different from cchardet?
----------------------------------------

`cchardet <https://github.com/faust-streaming/faust-cchardet>`_ wraps
Mozilla's uchardet C/C++ library. Key differences:

- **Accuracy:** chardet achieves 99.7% vs cchardet's 59.8%.
- **Speed:** cchardet is about 9% faster in aggregate (0.69s for
  cchardet 3.2.0 vs 0.75s for chardet across 3,137 files) and has the
  lower median (0.04 vs 0.13ms); chardet has the better tail (p99 1.65
  vs 1.87ms) and a worst case 3.2x lower (7.1 vs 22.5ms).
- **Memory:** chardet's peak footprint is 2.3x smaller (28.6 vs
  64.5 MiB traced) with lower RSS (160 vs 187 MiB).
- **Encoding breadth:** chardet supports 49 more encodings than cchardet,
  including EBCDIC, Mac, Baltic, and BOM-less UTF-16/32.
- **Binary files:** chardet declines binary input with a ``mime_type``
  identifying the format; cchardet has no binary handling at all.
- **Dependencies:** chardet has zero runtime dependencies and a
  pure-Python fallback; its compiled wheels are optional and the sdist
  builds without a C compiler. cchardet requires a C compiler to build
  from source.

Is chardet thread-safe?
-------------------------

:func:`chardet.detect` and :func:`chardet.detect_all` are fully
thread-safe and can be called concurrently from any number of threads.

:class:`~chardet.UniversalDetector` instances are **not** thread-safe.
Create one instance per thread when using the streaming API.

``UniversalDetector`` uses the same detection pipeline as ``detect()``
and ``detect_all()``, so results are identical regardless of which API
you use.

Does chardet work on PyPy?
---------------------------

Yes. chardet's pure-Python wheel works on PyPy without modification.
The optional compiled builds (mypyc and Cython) are CPython-only; PyPy
uses the pure-Python code path automatically, and pays nothing for their
existence --- the compiled scoring kernel is the only consumer of the
data layout it introduces, so an interpreted install takes the same path
it always did.

PyPy is best judged by percentile rather than throughput. Its median
detection (0.18--0.19ms) is close to compiled CPython, but its p99 is
7.3--7.5ms against 1.5--1.7ms, because the JIT never warms up on rare,
large inputs. On typical documents it is competitive with the compiled
wheel; over the whole test suite it is about 2.7x slower.
