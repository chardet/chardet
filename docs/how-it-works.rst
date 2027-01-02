How It Works
============

chardet uses a multi-stage detection pipeline. Each stage either returns a
definitive result or passes to the next, progressing from cheap deterministic
checks to more expensive statistical analysis.

Detection Pipeline
------------------

When you call :func:`chardet.detect`, data flows through these stages in
order:

1. **BOM Detection** — Checks for a byte order mark at the start of the
   data. If found, returns ``UTF-8-SIG``, ``UTF-16``, ``UTF-32``, or
   ``utf-7`` with confidence 1.0, but only when the rest of the examined
   window decodes under that encoding; a mark on bytes that do not
   decode is passed over. A charset declaration behind a UTF-8, UTF-16, or
   UTF-32 mark doesn't change the encoding, but it does set the MIME type.
   The UTF-7 signature (``+/v8-``) is ASCII bytes, so it yields to a file
   signature or a charset declaration like the answers in step 3. A PDF behind
   a UTF-8 mark is still a PDF.

2. **UTF-16/32 Patterns** — Detects BOM-less UTF-16 and UTF-32 by
   analyzing null-byte patterns. Interleaved null bytes strongly indicate
   UTF-16; groups of three null bytes indicate UTF-32. ASCII records
   separated by nulls, such as ``find -print0`` output, are not UTF-16:
   when fewer than three quarters of the code units carry a null and the
   data is null-separated printable ASCII, or valid UTF-8 with at least
   one multi-byte character, the pattern is rejected.
   A decoding with two null characters in a row before its end is rejected
   too if they come within the first 8 characters, or if it also holds
   control characters: that is a zero-filled binary field, as in the header
   of a pickle.
   So is one where letters from unrelated scripts sit next to each other,
   like a Thai letter beside a Han one, or where more than 5% of the
   characters are unassigned or private. The bytes of a small binary file
   decode that way, while real text changes script between words.
   A small image or archive can have the same null pattern, so data that
   starts with one of the signatures in step 4 is reported as that file
   type instead.
   The result has to decode the whole window, like every other answer.

3. **Escape Sequences** — Identifies escape-based encodings like
   ISO-2022-JP, ISO-2022-KR, HZ-GB-2312, and UTF-7 by matching their
   characteristic escape byte sequences, then decoding the whole window
   to confirm. Escape sequences are ASCII bytes that a binary container
   (such as a TAR archive or ASCII PDF) or a page in any charset can
   hold, so a file signature from step 4 beats the answer (except for
   short printable prefixes whose only control bytes are ISO-2022 shifts
   and escapes), and when the page has a charset declaration (step 6)
   that decodes it, the declaration wins, as it does in a browser. The
   one exception is an ISO-2022 answer on a page that declares an
   ISO-2022 name, where the escape sequences pick the variant.

   A ``+`` followed by letters is common in plain ASCII, so a UTF-7
   shifted run counts only when it decodes to text that shares a script.
   Each decoded character's Unicode Script is looked up in a table
   generated from ``Scripts.txt``, and the run has to have one in
   common: Cyrillic with punctuation and digits passes, Han with kana
   passes, and Han next to Georgian does not. Neither does a run with an
   unassigned or private-use code point. The file path
   ``pkg-1.0+dfsg/LICENSES/Qt-`` decodes to four scripts, so it stays
   ASCII. A ``+`` inside an email address, as in
   ``user+detail@example.com``, in the ``mappings`` of a source map, or in
   ``SIP+D2U``, a service name in DNS zone files, is never read as a shift.

   A run of one character has no neighbor to share a script with, so
   the character has to be a plausible one by itself. Its script must be
   one of the Recommended Scripts of UAX #31, the ones in widespread
   modern use. Han and Hangul are on that list and are large enough that
   stray ASCII lands in them often, so a lone character of either must
   also be in GB 2312, Big5, JIS X 0208 or KS X 1001. That keeps
   ``WxH+X+Y`` and ``U+039A`` as ASCII.

4. **Magic Number Detection** — Identifies binary file types (PNG, JPEG,
   PDF, ZIP, etc.) by their magic number signatures. A match returns
   immediately with ``encoding=None`` and a specific ``mime_type`` (e.g.,
   ``"image/png"``). ZIP-based formats like XLSX, DOCX, and EPUB are
   further distinguished by inspecting entry filenames. A signature of
   four printable bytes or fewer, such as ``MZ`` or ``ID3``, can also be
   the first word of a text file, so it only counts when the first 64
   bytes hold a null or another control byte other than tab, line feed,
   or carriage return. Real files in those formats always have one in
   their header. Without one, the stage gives no answer and the later
   stages decide. A TAR archive starts with the name of its first member,
   which can look like one of those signatures too, as ``MZreadme.txt``
   does. A valid TAR header wins over such a name, but not over a
   signature that stands on its own, like PNG's or a real executable's.

5. **Binary Detection** — If more than 1% of the bytes are control
   bytes other than whitespace (nulls included), and the data is neither
   valid UTF-8, nor ASCII with sparse nulls, nor shaped like EBCDIC
   text, it is classified as binary (encoding ``None``). Control
   bytes that belong to ANSI escape sequences don't count, and neither do
   backspaces between text characters, which manual pages use for bold
   and underlined text. A Ctrl-Z at the very end doesn't count either:
   it marks the end of the file in old DOS text.

6. **Markup Charset** — Extracts explicit charset declarations from
   ``<meta charset="...">`` tags and ``http-equiv="Content-Type"``
   content attributes, ``<?xml encoding="..."?>`` processing
   instructions (in EBCDIC as well as ASCII), a CSS
   ``@charset "...";`` rule at the very start of a style sheet (in the
   exact form CSS Syntax Level 3 requires), and PEP 263
   ``# -*- coding: ... -*-`` cookies in the first two lines of Python
   source, where line 2 counts only when line 1 is blank or a comment.
   Markup declarations are read the way the WHATWG prescan reads them:
   comments are skipped, a ``<meta`` inside a tag's quoted attribute
   value (another meta's included) is not a tag and a ``<!--`` there
   does not open a comment, a UTF-16 label found in ASCII
   bytes is read as UTF-8 (a UTF-16 or UTF-32 PEP 263 cookie is ignored,
   since Python cannot read the file under it), and ``x-user-defined`` means
   Windows-1252. An XML declaration counts only at the start of the
   document, where a byte order mark, whitespace, and comments may
   come before it. A ``utf-7`` or
   ``hz-gb-2312`` label is ignored in every scanner, the PEP 263 cookie
   included, because both decoders can turn inert ASCII into tags; a
   genuine stream in either is still found by the escape stage. An
   EBCDIC label is ignored in the ASCII scans for the UTF-16 reason,
   EBCDIC markup not being readable as ASCII, and is honored only in the
   EBCDIC scan. A
   declaration counts only if the declared encoding, or its Windows
   superset for
   Shift_JIS and EUC-KR, decodes the whole examined window, and it does
   not override data that is valid multi-byte UTF-8, which is reported
   as UTF-8 with the markup MIME type.

7. **ASCII Check** — If every byte is printable ASCII, tab, newline,
   vertical tab, form feed, or carriage return, returns ``ascii`` at
   confidence 1.0. Sparse null separators, up to 5% of the data, and
   Ctrl-Z at the very end are tolerated at 0.99.

8. **UTF-8 Validation** — Tests whether the data is valid UTF-8 by
   checking multi-byte sequence structure. UTF-8 has very distinctive
   byte patterns that are unlikely to occur in other encodings.

9. **Byte Validity Filtering** — Eliminates every candidate encoding
   that cannot decode the data. A single-byte codec that leaves only a
   few byte values undefined is checked by looking for those bytes, which
   gives the same answer as decoding and is much faster. Every other
   candidate is decoded with its Python codec, and any that raises a
   decode error is eliminated. An incomplete multi-byte sequence at the
   very end of the data does not count as an error: detection input is
   usually a prefix of a larger whole, so a partial trailing character
   means the input was cut mid-character rather than that the encoding
   is wrong.
   This stage and the four after it read at most the first 256 KiB of
   the window, which is above the default ``max_bytes``; past that cap
   the winner is still decoded over the whole window, and a winner that
   fails yields to the next candidate that decodes.

10. **CJK Gating** — Eliminates CJK candidates that lack genuine
    multi-byte structure. Checks pair ratio, high-byte count, byte
    coverage, and lead byte diversity to prevent false CJK matches on
    single-byte data. All hiragana share one lead byte and all katakana
    another, so text in kana alone passes on its number of distinct kana.
    Half-width katakana are single bytes in Shift_JIS. Data that is
    spelled like Japanese when read that way is gated and scored with its
    katakana written in full width.

11. **Structural Probing** — For multi-byte encodings (CJK), analyzes
    byte sequences to verify they follow the encoding's structural rules
    (lead byte / trail byte patterns, valid ranges).

12. **Statistical Scoring** — Scores remaining candidates using pre-trained
    bigram frequency models. Each model captures the characteristic byte
    pair frequencies of a language written in a specific encoding. A
    candidate's score is the cosine similarity between the input's byte
    pairs and its model, scaled down by the share of the input's weight
    that falls on non-ASCII byte pairs the model has never seen. The
    cosine alone only rewards matches, which on a short input lets one
    coincidence beat a model that knows every pair in it. Candidates
    whose cosines are tied keep their tie, and post-processing breaks
    it. The candidate with the highest score wins.

13. **Post-processing** — Resolves confusion groups (encodings that are
    statistically hard to distinguish), demotes niche Latin encodings
    when a more common alternative scores similarly, and promotes KOI8-T
    when appropriate.  When statistical scores are effectively tied,
    small priors break the deadlock: a Windows code page wins a dead
    heat with its ISO subset, the more prevalent encoding era wins
    evidence-free dead heats, bare-``\r`` line endings promote
    classic-Mac candidates, and a winner from a language with no
    documented legacy-encoding population (say, Scottish Gaelic in
    ISO-8859-14) yields to a mainstream rival scoring within a hair.
    These priors only ever act inside narrow score bands — a genuine
    file in any supported language wins on its own evidence.  Last, a
    winner whose only multi-byte evidence is a sequence cut off at the
    end of the input yields to the best rival that decodes the complete
    input.

Confidence Scores
-----------------

The confidence score (0.0 to 1.0) reflects how the result was determined:

- **1.0** — BOM detected, pure ASCII, or a recognized binary file
  signature (encoding ``None`` with a specific ``mime_type``)
- **0.99** — ASCII with sparse null separators or a Ctrl-Z at the end
- **0.95** — Deterministic match (escape sequences, markup charset,
  BOM-less UTF-16/32, binary detection)
- **0.80–0.99** — UTF-8 detection. Confidence scales with the proportion of
  multi-byte sequences in the data.
- **Usually below 0.95** — Statistical ranking. Higher scores mean the
  data better matches the encoding's expected byte pair frequencies. A
  CJK result whose high bytes almost all form valid multi-byte pairs is
  boosted and can reach 1.0.
- **0.10** — The ``no_match_encoding`` sentinel, returned when no
  candidate survives; if the sentinel itself is ruled out by the
  encoding filters, the result is encoding ``None`` at 0.0.

Internal pipeline stages may temporarily boost confidence above 1.0 for
ranking purposes; ``run_pipeline`` clamps all final results to [0.0, 1.0].

A confidence of ``0.95`` with encoding ``None`` means the data appears to be
binary (not text).

Language Detection
------------------

chardet also returns the detected language alongside the encoding. Language
detection uses three tiers:

1. **Single-language encodings** — Encodings like Big5 (Chinese), EUC-JP
   (Japanese), or ISO-8859-7 (Greek) unambiguously identify the language.

2. **Multi-language encoding models** — For encodings shared across
   languages (e.g., windows-1252 is used for French, German, Spanish,
   etc.), the language is the one whose bigram model won. When the
   encoding was ranked statistically, that is the model the ranking
   chose; when it came from a deterministic stage, such as a declared
   charset, the encoding's language models are scored here.

3. **UTF-8 fallback** — For any result still without a language, such
   as Unicode encodings (UTF-8, UTF-16, UTF-32) or ASCII, the text is
   transcoded to UTF-8 and scored against the UTF-8 bigram models for
   all supported languages.

Tiers 2 and 3 compare bigram profiles by cosine similarity, as the
encoding ranking does, but in a weighted space: the input's bigrams are
weighted by how rare each is across all models (its IDF), and each
language model is normalized under the square root of the same weights.
The encoding ranking weights only the input. That is right for telling
encodings apart, where the rare bigrams are the evidence, but with 49
languages in play it let one high-IDF bigram that two languages share,
such as the UTF-8 pair for ``é``, outweigh every bigram that tells them
apart, and French text came back Hungarian. Charging each model for its
own rare bigrams restores the common bigrams' vote.  On inputs under
128 bytes, a rare-language label (Scottish Gaelic, Welsh, Irish,
Breton) that leads the best mainstream language by less than 0.06 is
reported under the mainstream language instead.
