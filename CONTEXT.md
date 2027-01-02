# chardet

chardet detects the character encoding of a byte string and the language of its decoded text. Detection is a sequential pipeline: cheap deterministic checks (BOM, magic numbers, escape sequences) run first, followed by byte-validity filtering and finally statistical scoring against pre-trained bigram models. Each stage either commits a result, prunes the candidate set, scores survivors, or refines the final ranking.

## Language

### Result shape

**DetectionResult**:
A frozen dataclass holding `encoding`, `confidence`, `language`, and `mime_type` for one detection candidate.

**Confidence**:
A score in `[0.0, 1.0]` reflecting how the result was determined: 1.0 for BOM, 0.95 for deterministic stages (escape, markup, ASCII, BOM-less UTF-16/32, binary), 0.80–0.99 for UTF-8 scaled by multi-byte ratio, and lower scores for statistical ranking.

**Binary** (the `encoding=None` case):
A detection outcome where data is classified as not-text — null bytes, high control-character ratio, or a recognized binary file signature. Distinct from the **Binary detection stage** that produces it.

**Binary sample**:
A file in the test data that is not text, stored under the MIME type chardet should report for it. The right answer for its encoding is **Binary**, for chardet and for every detector it is compared with.

### Pipeline architecture

**Pipeline**:
The full sequence of stages in `chardet.pipeline/`, composed by `run_pipeline`. Stateless per-stage; per-call state lives in `PipelineContext`.

**Orchestrator**:
The `run_pipeline` / `_run_pipeline_core` pair in `pipeline/orchestrator.py` that calls each stage in order and threads the `PipelineContext`. A single function, not a dispatcher — see ADR-0001.

**PipelineContext**:
The mutable per-run state object created by `run_pipeline` and threaded through stages. Holds caches (`analysis_cache`, `mb_scores`, `mb_coverage`, `non_ascii_count`) so later stages can reuse work done earlier.

**Stage**:
A function in `chardet.pipeline.<name>` invoked by the **Orchestrator**. Stateless w.r.t. module-level state. Stages come in four kinds:

- **Early-exit stage** — returns a `DetectionResult` to halt the pipeline (BOM, UTF-16/32 patterns, escape, magic, binary, markup, ASCII, UTF-8) or `None` to pass through.
- **Filter stage** — removes candidates from the working set (byte-validity filtering, CJK gating).
- **Scoring stage** — assigns scores to surviving candidates (structural probing, statistical scoring).
- **Refinement stage** — rewrites a result list after scoring (postprocess, language detection).

### Pipeline stages

Listed in execution order. Each stage's name matches its module in `chardet.pipeline/`.

1. **BOM** — byte order mark detection. Confidence 1.0.
2. **UTF-16/32 patterns** — null-byte patterns for BOM-less Unicode. A UTF-16 reading whose scripts change in the middle of words is binary data, not text. Yields to a file signature, since a small image or archive can have the same pattern.
3. **Escape sequences** — ISO-2022-JP/KR, HZ-GB-2312, UTF-7. Yields to a file signature (since 7-bit archives and binary formats can carry valid escape bytes) or a charset declaration.
4. **Magic numbers** — 80+ binary file signatures (PNG, PDF, ZIP, etc.) plus ZIP-entry-name disambiguation for OOXML/EPUB.
5. **Binary detection** — null-byte / control-char threshold for unrecognized binary. EBCDIC tab/newline controls do not count as binary evidence when the data is high-byte-dominated (plausibly EBCDIC text).
6. **Markup charset** — `<meta charset>`, `<?xml encoding>`, CSS `@charset`, PEP 263 coding-declaration extraction, including declarations inside EBCDIC-encoded markup. The stage owns the whole decision: it walks the **declaration**s the parser yields, stops at the first whose name (or Windows superset, see **markup superset promotion**) decodes the window, answers with it if the caller's filters allow it and with nothing if they don't, decodes each failed encoding once however often the head repeats it, and yields to the UTF-8 precheck when the data has genuine multi-byte UTF-8 structure, keeping the declaration's MIME type.
7. **ASCII** — pure-7-bit fast path.
8. **UTF-8 validation** — multi-byte structural check.
9. **Byte-validity filtering** — drop candidates whose codec cannot decode the data. An incomplete multi-byte sequence at the very end is tolerated, since the input is usually a prefix of a larger whole.
10. **CJK gating** — drop CJK candidates lacking multi-byte structure (pair ratio, high-byte count, byte coverage, lead-byte diversity).
11. **Structural probing** — score multi-byte encoding fit (`pipeline/structural.py`).
12. **Statistical scoring** — bigram cosine similarity against language-specific **BigramProfile**s.
13. **Post-processing** — chained rank corrections, weakest evidence first: **dead-heat superset promotion**, **era-prevalence prior**, **rare-language arbitration**, **confusion-group resolution**, **niche Latin demotion**, **KOI8-T promotion**, **classic-Mac line-ending promotion**.
14. **Language detection** — three-tier fill of the `language` field on every result.

### Detection concepts

**Encoding era** (`EncodingEra`):
A bit-flag classification of encodings into `MODERN_WEB`, `LEGACY_ISO`, `LEGACY_MAC`, `LEGACY_REGIONAL`, `DOS`, and `MAINFRAME`. The public-API `encoding_era` parameter narrows the candidate set before detection runs.

**Examination window** (`max_bytes`):
The caller-controlled bound on how much of the input detection looks at, set by the public `max_bytes` parameter. The only public lever over how much data detection consumes. Distinct from an **evidence cap**. Every answer must decode the window under its **public name**: each early-exit stage checks its own result, the past-cap validity hold checks the ranking, and **rendering** checks the remapped names.

**Exhaustive check**:
A detection check that is exact over every byte of the **examination window**: BOM, magic numbers, UTF-8 structural validation, ASCII, binary detection, and escape-sequence *presence*. An exhaustive check's verdict cannot be wrong about bytes it was given — chardet never calls data UTF-8 that is not valid UTF-8 throughout the window.

**Evidence cap**:
An internal, unoverridable bound on how much of the **examination window** a filtering, validation, or scoring stage consumes before its answer is considered converged (statistical scoring, language detection, postprocess evidence scans, UTF-16/32 sampling all carry one). A convergence bound, not a correctness bound: more bytes are not expected to change the answer. Evidence caps are documented, not hidden; **exhaustive checks** take none.

**Encoding superset relationship** (`EncodingInfo.superset`):
The codec fact that a Windows/CP code page stands in for an encoding in practice (CP932 for Shift_JIS, Windows-1252 for ISO-8859-1, CP949 for EUC-KR). Owned by the registry, one field per encoding, ADR-0007. Not byte-for-byte: the Windows code pages leave a few C1 positions undefined that the ISO standards map, and cp1250 places some letters differently from iso8859-2, so every code that swaps one name for the other checks the data first. The three applications below share the fact and apply it at different times.

**Declaration** (`markup.Declaration`, `markup.iter_declarations`):
One charset label found in the head of the data, resolved to a registry name (or `None` when no codec answers to it) with the MIME type of the construct it sat in. `iter_declarations` is the Markup stage's parser seam: it yields every declaration in scan order (CSS `@charset` rule, XML prolog, meta tags in document order, EBCDIC markup, PEP 263 cookie) and decodes nothing, so the WHATWG and PEP 263 parsing rules are testable without a window decode.

**Markup superset promotion**:
Internal pipeline behavior in `pipeline/markup.py`. When the markup-declared encoding is a known subset (Shift_JIS, EUC-KR) and structural evidence supports the superset, or the name the caller would see cannot decode the window while the superset can, the answer is the superset (CP932, CP949). Always-on, one decision path inside the Markup charset stage (`_declared_answer`), ordered so a clean declared page costs one window decode. Its table is derived from the **encoding superset relationship**, filtered to the multi-byte CJK encodings.

**BigramProfile**:
A frozen pre-computed weighted byte-bigram representation for one (language, encoding) pair, loaded once from the **model file** and reused across calls. Used for cosine-similarity scoring in the Statistical stage.

**Confusion group**:
A set of encodings that statistical scoring cannot reliably separate (e.g. ISO-8859-1 / Windows-1252 / ISO-8859-15 on Western text). Resolved by **confusion-group resolution** in `pipeline/confusion.py`.

**Distinguishing byte map**:
A pre-computed mapping of (encoding-pair) → (set of bytes whose Unicode category differs between the two), bundled as the **confusion data file** `confusion.bin`. The data structure that drives confusion-group resolution.

**Category voting**:
A confusion-resolution mechanism. For each *occurrence* of a distinguishing byte, vote for the encoding whose Unicode-category reading is more plausible **in context**: a letter reading is demoted below punctuation when its neighbors give it no word shape (no letter neighbors, or a lowercase letter jammed against a following capital). Votes earned by demoting an impossible letter reading form the **demotion margin**.

**Bigram rescoring**:
The model-evidence confusion-resolution mechanism: rescore the tied candidates against their bigram profiles, restricted twice over — to data positions containing distinguishing bytes, and to the language models the pair can be compared in (see **Comparable languages**). Decides the pair unless the category vote's demotion margin is decisive — evidence *against* an impossible reading outranks the rescore's prose-typicality, but a vote won on naive letter preference defers to it.

**Comparable languages**:
The language models a confusion pair may be scored under. Taking the best score over *every* variant lets an encoding win on language coverage its rival lacks — a Hungarian document scores higher against iso8859-2's Czech model than against iso8859-16's Hungarian one — so the comparison drops languages only one side models. This makes confusion resolution a consumer of `DetectionResult.language`: the restriction applies only when both results report languages inside the shared set, and otherwise falls back to comparing every variant. The art pseudo-language is exempt, since it is not a language.

**Art-model exemption**:
Confusion resolution never reviews a result won by the art model's pseudo-language (no linguistic content): voting and rescoring reason about prose, which box-drawing data is not.

**Statistical dead heat**:
A ranking state where multiple encodings score within noise of each other because the data's high-byte bigrams carry no weight in the top candidate's models — the order is an artifact of candidate enumeration, not evidence.

**Pruning contract**:
The declared surface on the Post-processing stage (`scoring_floor`, `forced_encodings` in `pipeline/postprocess.py`) stating how far below the top the rank corrections can reach and which encodings they look up by name. Statistical scoring's pruned path must score exactly everything the contract covers, so `detect()` matches the full ranking everywhere a correction can look. One deliberate exception sits outside the contract: the decode-safety flip scans the ranking as given, pruned tails included — a measured trade-off recorded in its docstring. Pinned by a corpus parity sweep in the test suite (sampled by default, full in the accuracy CI job).

**Rank correction**:
One of the chained fixes post-processing applies to the statistical ranking after scoring, weakest evidence first (`pipeline/postprocess.py`). Each one moves a candidate only on a stated trigger; the entries below are the current set, their order is pinned by a test, and the **pruning contract** says how far down the ranking any of them may look.

**Dead-heat superset promotion**:
Postprocess rank correction. On a **statistical dead heat** between an encoding and its Windows superset (Shift_JIS/CP932, EUC-KR/CP949), promote the superset — it is never a worse answer. Its table is derived from the **encoding superset relationship** with the same CJK filter as **markup superset promotion**; reaching the ISO/Windows pairs would be an accuracy change to measure, not a refactor (ADR-0007).

**Era-prevalence prior**:
Postprocess rank correction. On a **statistical dead heat**, promote the candidate from the most prevalent **encoding era** (modern web first, mainframe last). Fires only when the top result has no high-byte evidence at all.

**Rare-language arbitration**:
Postprocess rank correction. When a winner from the hand-audited rare-language set leads the best prevalent-language candidate by less than a small margin *and* sits below an absolute-confidence ceiling, the prevalent candidate is promoted. A graded prior about legacy-era document populations, admissible only where byte evidence failed to discriminate; genuine rare-language text fails both gates. Set membership, rationale, and revision protocol live in ADR-0005; the gate boundary is guarded by sentinel files in test-data.

**Classic-Mac line-ending promotion**:
Postprocess rank correction. Data whose line endings are bare carriage returns is near-certainly classic-Mac text; a LEGACY_MAC candidate scoring close to a non-Mac winner is promoted. Platform evidence — deliberately ordered after the priors so it can override them.

**Niche Latin demotion**:
Postprocess rank correction. When a niche Latin encoding (e.g. ISO-8859-16) outranks a common one but the data contains none of the niche encoding's distinguishing bytes, demote it.

**KOI8-T promotion**:
Postprocess rank correction targeting Tajik Cyrillic, where statistical scoring under-ranks KOI8-T relative to its near-twin KOI8-U.

**Three-tier language detection**:
The language-detection strategy in `pipeline/language.py`: (1) single-language encodings map directly to a language, (2) multi-language encodings pick the best-matching **BigramProfile**, (3) Unicode encodings (UTF-8/16/32) decode-then-score against byte-level bigram profiles.

**CJK gating**:
The filter applied between byte-validity and structural probing that drops CJK candidates lacking genuine multi-byte structure. Prevents false CJK matches on single-byte data. Half-width katakana are single bytes in Shift_JIS, so data spelled like them is gated and scored in full width (`pipeline/kana.py`).

### Public-API outputs

**Detection request** (`_request.DetectionRequest`):
One call's resolved options and the work they drive. `detect`, `detect_all`, and `UniversalDetector` are adapters over it (`chardetect` goes through `detect`): `resolve` validates the public keyword arguments and owns their deprecation warnings, `run` calls the **Orchestrator**, and `render` turns the ranked results into the dicts callers see.

**Rendering** (`DetectionRequest.render`):
Turning ranked `DetectionResult`s into public dicts: the **preferred-superset remapping** when asked for, then the **display name**, each checked against the **examination window** so the reported name decodes it. Also where `detect_all`'s threshold filter, sort, and one-name-once rule live.

**Public name**:
The encoding name the caller sees after **rendering**. `output_names.decodes_under_public_name` is the one predicate for "does this data decode under that name", used by rendering and by the decode-safety flip in post-processing. Decoding is the whole promise, with one exception: `Big5` must also give the same text as `big5hkscs`, because the two codecs disagree on 243 byte pairs (ADR-0008).

**Canonical name**:
The internal codec name a stage produces (e.g. `windows-1252`, `cp932`). Lowercase, codec-registry-matched.

**Display name**:
The string returned to library callers after `apply_compat_names` runs (e.g. `Windows-1252`, `CP932`). Driven by `compat_names=True` (the default), which maps internal canonical names to chardet's historical display casing.

**Preferred-superset remapping** (`prefer_superset=True`):
The output transform in `output_names.apply_preferred_superset` that remaps a detected subset codec to its Windows superset before returning. Off by default; opt-in. The pairs it applies are `output_names.PREFERRED_SUPERSET`, a frozen *selection* of the **encoding superset relationship**, not the relation itself: the table is public through `UniversalDetector.LEGACY_MAP`, so adding a pair changes the option's output (ADR-0007).

### Accuracy evaluation

**Equivalence rule**:
A predicate in `evaluation.py` that decides whether a detected `(encoding, language)` pair is *acceptable* given an expected pair. Distinct from byte-level equality.

**Superset acceptance**:
The directional equivalence rule that counts a superset detection as correct when a subset was expected (utf-8 acceptable for ascii, Windows-1252 for ISO-8859-1, GB18030 for GB2312). Test-suite-only — the production pipeline never sees this.

**Encoding group** / **Language group**:
Bidirectional equivalence sets in `evaluation.py`. Members are interchangeable for accuracy purposes (e.g. the ISO-2022-JP variants, or Slovak/Czech).

### Data

**Model file** (`src/chardet/models/models.bin`):
The v3 dense zlib-compressed binary file holding all **BigramProfile**s, indexed by `language/encoding` keys, one zlib stream each.

**Model artifacts**:
The digest-locked file set the trainer writes as one unit: the **model file** plus `rowmax.bin` (per-model row maxima for upper-bound prescreening) and `idf.bin` (quantized IDF weights for input-profile construction). `rowmax.bin` embeds the SHA-256 of the model file it was computed from and is written last as the set's commit marker: an interrupted or partial write leaves a digest mismatch that is rejected at load time. `idf.bin` is validated by size only, which the write order covers — it is never valid to rewrite one member alone.

**Confusion data file** (`src/chardet/pipeline/confusion.bin`):
The binary file holding pre-computed **distinguishing byte map**s for all **confusion group** pairs.

**Training data**:
Byte samples from CulturaX, MADLAD-400, and Wikipedia used to fit the bigram profiles. Cached in `data/`, gitignored, never shipped.

**Test data**:
The `chardet/test-data` GitHub repo, cloned to `tests/data/` on first test run, tagged at the matching release version. The accuracy suite parametrizes over its files.

**Content fingerprinting**:
The mechanism in `scripts/verify_no_overlap.py` that excludes any training-data document whose hashed content also appears in the test-data repo. Guarantees no train/test overlap.

## Relationships

- A detection call produces 1+ **DetectionResult**s — one for `detect`, a ranked list for `detect_all`.
- A **DetectionResult** carries exactly one `encoding`, one `language`, one `mime_type`, one `confidence`.
- The **Pipeline** is an ordered composition of **Stage**s, each of one of four kinds.
- A **Stage** reads/writes the per-call **PipelineContext**; no module-level mutable state is shared across calls.
- A **BigramProfile** belongs to exactly one (language, encoding) pair; multiple profiles share an encoding when it serves multiple languages.
- A **Confusion group** is 2+ encodings; **Distinguishing byte maps** are keyed by ordered pairs within the group.
- **Markup superset promotion**, **Dead-heat superset promotion**, **Preferred-superset remapping**, and **Superset acceptance** all rely on the same **Encoding superset relationship** but apply it at different times — detection / ranking / output / evaluation respectively. The first two derive their tables from the registry field; the third is a frozen public selection; the fourth is test-only (ADR-0002).
- Every public entry point is an adapter over one **Detection request**; **rendering** is the only place output names are applied.

## Example dialogue

> **Architecture session:** "I want to factor postprocess into typed dispatch."
> **CONTEXT.md says:** Postprocess is a single **Refinement stage**. Its three operations — **confusion-group resolution**, **niche Latin demotion**, **KOI8-T promotion** — are chained, not pluggable. ADR-0001 also rejects typed-stage dispatch on performance grounds.

> **Architecture session:** "There's `prefer_superset`-style logic in `markup.py`. We should consolidate."
> **CONTEXT.md says:** No — those are two distinct concepts. **Markup superset promotion** is internal pipeline behavior gated on structural evidence; **preferred-superset remapping** is a post-detection output transform driven by a public-API flag. They share the underlying **encoding superset relationship**, but operate at different times.

## Flagged ambiguities

- **"superset"** appears in four places: **markup superset promotion** and **dead-heat superset promotion** (pipeline), **preferred-superset remapping** (output), **superset acceptance** (evaluation). The codec fact has one owner, `EncodingInfo.superset`; the applications stay separate and operate at different times on different units. Don't conflate, and don't derive the output selection from the registry (ADR-0007).
- **"binary"** is both an outcome (the `encoding=None` result) and a stage name (`pipeline/binary.py`). Disambiguate by saying "the **Binary detection stage**" vs. "a **binary** result".
- **"model"** is overloaded: the **model file** holds many **BigramProfile**s, but casual prose sometimes uses "the model" for a single profile and sometimes for the whole file. Prefer **BigramProfile** for the unit, **model file** for the artifact.
- **"BigramProfile"** collides with code: this glossary uses it for a trained (language, encoding) profile in the **model file**, but the `BigramProfile` *class* in `models/__init__.py` is the weighted bigram distribution computed from the *input data* at detection time. The trained side is a raw lookup table, not an instance of that class. When precision matters, say "trained model table" vs. "input profile".
- **"uncapped"** is colloquial for calling with `max_bytes=len(data)`. It does *not* mean every stage examines every byte — **exhaustive checks** do, stages with an **evidence cap** do not. Avoid the word in docs and README prose; state the `max_bytes` value used instead.
- **"language"** refers to (1) the field on **DetectionResult**, (2) the **language detection** stage that fills it, and (3) the language part of a **BigramProfile** key. Usually clear from context.
