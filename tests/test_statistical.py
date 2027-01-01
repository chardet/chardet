# tests/test_statistical.py
from __future__ import annotations

import os
from pathlib import Path

import pytest
from utils import collect_test_files

from chardet.enums import EncodingEra
from chardet.models import (
    BigramProfile,
    _get_model_norms,
    coverage_with_profile,
    get_enc_index,
    score_with_profile,
)
from chardet.pipeline import DetectionResult
from chardet.pipeline import statistical as statistical_mod
from chardet.pipeline.orchestrator import _STAT_SCORE_MAX_BYTES
from chardet.pipeline.postprocess import forced_encodings, scoring_floor
from chardet.pipeline.statistical import (
    _MIN_NONZERO_FOR_PRESCREEN,
    _split_variants,
    score_candidates,
)
from chardet.registry import REGISTRY, get_candidates

#: mypyc checks native types at runtime, so a compiled build raises
#: TypeError on the float row weights some tests use to reach the row-bound
#: fallback.  That fallback guards the sumprod branch, which only an
#: interpreted build takes.
_needs_interpreted_build = pytest.mark.skipif(
    statistical_mod.__file__.endswith((".so", ".pyd")),
    reason="uses values the compiled module's native types reject",
)

#: Compiled code calls ``get_enc_index`` directly instead of looking it up in
#: the module, so a test that replaces it only works on an interpreted build.
_replaces_the_model_index = pytest.mark.skipif(
    statistical_mod.__file__.endswith((".so", ".pyd")),
    reason="compiled code does not see a replaced get_enc_index",
)


@pytest.mark.parametrize(
    ("row_type", "takes_sumprod"),
    [(int, True), pytest.param(float, False, marks=_needs_interpreted_build)],
)
def test_row_bound_sumprod_branch_matches_loop(
    monkeypatch: pytest.MonkeyPatch, row_type: type, *, takes_sumprod: bool
) -> None:
    """Run the row-bound sumprod branch on every Python through a stand-in.

    ``math.sumprod`` is new in 3.12, so on 3.10 and 3.11 the branch never
    runs on its own.  The stand-in is a plain loop; non-integer row weights
    must skip it and keep the original arithmetic.
    """
    calls: list[int] = []

    def stand_in(p: tuple[int, ...], q: tuple[int, ...]) -> int:
        calls.append(len(q))
        return sum(a * b for a, b in zip(p, q, strict=True))

    monkeypatch.setattr(statistical_mod, "_GATHER_DOT", True)
    monkeypatch.setattr(statistical_mod, "_KERNEL_COMPILED", False)
    monkeypatch.setattr(statistical_mod, "_sumprod", stand_in)
    profile = BigramProfile.from_weighted_freq({0x6162: 3, 0xE961: 5, 0xFF80: 7})
    profile.row_freq = [row_type(v) for v in profile.row_freq]
    candidates = get_candidates(EncodingEra.ALL)
    expected = _split_variants(candidates, profile)
    assert bool(calls) is takes_sumprod
    monkeypatch.setattr(statistical_mod, "_GATHER_DOT", False)
    assert _split_variants(candidates, profile) == expected


@pytest.mark.parametrize("weight", [1, 2**32, 2**80])
@pytest.mark.parametrize("indices", [[0x6162], [0x6162, 0xE961, 0xFF80]])
def test_row_bound_gather_matches_loop(
    monkeypatch: pytest.MonkeyPatch, weight: int, indices: list[int]
) -> None:
    monkeypatch.setattr(statistical_mod, "_GATHER_DOT", True)
    monkeypatch.setattr(statistical_mod, "_KERNEL_COMPILED", False)
    profile = BigramProfile.from_weighted_freq(
        {idx: weight + i for i, idx in enumerate(indices)}
    )
    candidates = get_candidates(EncodingEra.ALL)
    expected = _split_variants(candidates, profile)
    monkeypatch.setattr(statistical_mod, "_GATHER_DOT", False)
    assert _split_variants(candidates, profile) == expected


@_needs_interpreted_build
def test_row_bound_preserves_float_weight_arithmetic(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(statistical_mod, "_GATHER_DOT", True)
    monkeypatch.setattr(statistical_mod, "_KERNEL_COMPILED", False)
    profile = BigramProfile(b"abc")
    profile.nonzero_rows = [0, 1]
    profile.row_freq = [1e16, -(1e16 + 2)]
    monkeypatch.setattr(
        statistical_mod, "get_enc_index", lambda: {"cp1252": [("en", b"", "test")]}
    )
    monkeypatch.setattr(
        statistical_mod, "get_rowmax", lambda: {"test": bytes([3]) * 256}
    )
    monkeypatch.setattr(statistical_mod, "_get_model_norms", lambda: {"test": 1.0})
    candidates = (REGISTRY["cp1252"],)
    expected = _split_variants(candidates, profile)
    monkeypatch.setattr(statistical_mod, "_GATHER_DOT", False)
    assert _split_variants(candidates, profile) == expected


def test_score_candidates_returns_sorted_results():
    data = "Héllo wörld".encode("windows-1252")
    candidates = get_candidates(EncodingEra.MODERN_WEB)
    results = score_candidates(data, candidates)
    confidences = [r.confidence for r in results]
    assert confidences == sorted(confidences, reverse=True)


def test_score_candidates_returns_detection_results():
    data = b"Hello world"
    candidates = get_candidates(EncodingEra.MODERN_WEB)
    results = score_candidates(data, candidates)
    for r in results:
        assert isinstance(r, DetectionResult)


def test_score_candidates_empty_data():
    candidates = get_candidates(EncodingEra.MODERN_WEB)
    results = score_candidates(b"", candidates)
    assert len(results) == 0


def test_score_candidates_empty_candidates():
    results = score_candidates(b"Hello", ())
    assert len(results) == 0


def test_score_candidates_small_set_no_pool():
    candidates = tuple(
        e for e in get_candidates(EncodingEra.MODERN_WEB) if e.name == "utf-8"
    )
    results = score_candidates(b"Hello", candidates)
    assert len(results) <= len(candidates)


def test_score_candidates_no_matching_model():
    """Candidates with no statistical model should return an empty list."""
    # Use an encoding that definitely has no bigram model by filtering to
    # one that is not in the model index.  Structural encodings (ASCII,
    # UTF-*) are detected earlier in the pipeline and never reach statistical
    # scoring, but we can still test that score_candidates handles them.
    index = get_enc_index()
    no_model = [e for e in get_candidates(EncodingEra.ALL) if e.name not in index]
    if not no_model:
        pytest.skip("All candidates have models — cannot test no-model path")
    candidates = (no_model[0],)
    data = b"\xc1\xc2\xc3\xc4\xc5" * 10
    results = score_candidates(data, candidates)
    assert results == []


def test_correct_encoding_scores_highest():
    text = "Привет мир, как дела? Это тестовый текст на русском языке.".encode(
        "windows-1251"
    )
    candidates = get_candidates(EncodingEra.MODERN_WEB)
    results = score_candidates(text, candidates)
    assert len(results) > 0
    # windows-1251 should be among the top results
    top_names = [r.encoding for r in results[:3]]
    assert "cp1251" in top_names


# ---------------------------------------------------------------------------
# Upper-bound pruning
# ---------------------------------------------------------------------------

# Each sample must produce at least _MIN_NONZERO_FOR_PRESCREEN distinct
# bigrams or score_candidates takes the unpruned path for it and the
# pruned-vs-full comparison is vacuous; test_pruning_samples_engage_pruning
# enforces that.
_PRUNING_SAMPLES = [
    "Все счастливые семьи похожи друг на друга, каждая несчастливая семья "
    "несчастлива по-своему. Все смешалось в доме Облонских. Жена узнала, "
    "что муж был в связи с бывшею в их доме француженкою-гувернанткой.".encode(
        "windows-1251"
    ),
    "Héllo wörld café résumé naïve — l'élève français è déjà qui. Der "
    "große Bär läuft über die Straße; ¡el niño español comió jamón añejo "
    "ayer! À côté du fleuve, l'œuvre était déjà finie: ação, coração, "
    "pingüim, saudação, señor, jalapeño, øre, Åse, æble, þing, smörgås, "
    "crème brûlée.".encode("windows-1252"),
    "これは日本語の文章を検出するための試験用サンプルです。吾輩は猫である。"
    "名前はまだ無い。どこで生れたかとんと見当がつかぬ。何でも薄暗いじめじめ"
    "した所でニャーニャー泣いていた事だけは記憶している。".encode("cp932"),
    "中文编码检测测试样本，这是一段用于测试的中文文字。北冥有鱼，其名为鲲。"
    "鲲之大，不知其几千里也；化而为鸟，其名为鹏。鹏之背，不知其几千里也。"
    "怒而飞，其翼若垂天之云。".encode("gb18030"),
    "한국어 인코딩 감지 테스트를 위한 샘플 텍스트입니다. 나 보기가 역겨워 "
    "가실 때에는 말없이 고이 보내 드리우리다. 영변에 약산 진달래꽃 아름 "
    "따다 가실 길에 뿌리우리다.".encode("cp949"),
]


def test_pruning_samples_engage_pruning():
    """Every sample must be large enough for the pruned path to run."""
    for i, data in enumerate(_PRUNING_SAMPLES):
        nonzero = len(BigramProfile(data).nonzero)
        assert nonzero >= _MIN_NONZERO_FOR_PRESCREEN, (
            f"sample {i}: {nonzero} distinct bigrams — pruned path not engaged"
        )


def _assert_pruning_contract(
    pruned: list[DetectionResult], full: list[DetectionResult]
) -> None:
    """Assert pruned scoring honors the pruning contract against full scoring.

    Pruning may drop tail results, and encodings whose variants were partly
    skipped may report an understated tail score — but the winner, position
    1, everything at or above the contract's ``scoring_floor``, and every
    ``forced_encodings`` dependent must be present with scores identical to
    the full ranking, and no pruned score may ever exceed its full-ranking
    counterpart.
    """
    if not full:
        assert pruned == []
        return
    assert pruned, "pruned scoring returned no results where full scoring did"
    for i in range(min(2, len(full))):
        assert pruned[i].encoding == full[i].encoding
        assert pruned[i].confidence == pytest.approx(full[i].confidence, abs=1e-12)
        assert pruned[i].language == full[i].language

    # Never overstated (would corrupt the ranking).
    full_by_enc = {r.encoding: r for r in full}
    for r in pruned:
        assert r.confidence <= full_by_enc[r.encoding].confidence + 1e-12

    # Present and exact for everything a rank correction can examine ...
    top1 = full[0].confidence
    top2 = full[1].confidence if len(full) > 1 else 0.0
    floor = scoring_floor(top1, top2)
    pruned_by_enc = {r.encoding: r for r in pruned}
    near_top: list[str] = []
    for r in full:
        if r.confidence < floor:
            continue
        near_top.append(r.encoding)
        assert r.encoding in pruned_by_enc, (
            f"{r.encoding} pruned away above the contract floor"
        )
        p = pruned_by_enc[r.encoding]
        assert p.confidence == pytest.approx(r.confidence, abs=1e-12)
        assert p.language == r.language

    # ... and for every encoding the corrections look up by name.
    for enc in forced_encodings(near_top):
        if enc not in full_by_enc:
            continue
        assert enc in pruned_by_enc, f"forced encoding {enc} pruned away"
        assert pruned_by_enc[enc].confidence == pytest.approx(
            full_by_enc[enc].confidence, abs=1e-12
        )


@pytest.mark.parametrize("data", _PRUNING_SAMPLES, ids=range(len(_PRUNING_SAMPLES)))
def test_pruned_matches_full_ranking_at_top(data: bytes):
    """Pruned scoring must honor the pruning contract on the tuned samples."""
    candidates = get_candidates(EncodingEra.ALL)
    pruned = score_candidates(data, candidates)
    full = score_candidates(data, candidates, full_ranking=True)
    assert pruned, "pruned scoring returned no results"
    _assert_pruning_contract(pruned, full)


# Full-corpus parity is expensive on slow CI cells (pruned + full scoring
# per file), so the default run takes a deterministic 1-in-N sample and the
# accuracy CI job (and pre-release runs) set CHARDET_FULL_CORPUS_PARITY=1
# to sweep every file.
_CORPUS_SAMPLE_STRIDE = 20


def _corpus_params() -> list:
    """One param per (sampled) corpus file, id'd like the accuracy suite.

    Enumeration must not touch the network: when ``tests/data`` is absent
    this yields no cases instead of cloning at collection time, so offline
    runs and the coverage job can collect this module's data-free tests.
    """
    data_dir = Path(__file__).parent / "data"
    if not data_dir.is_dir():
        return []
    files = collect_test_files(data_dir)
    if os.environ.get("CHARDET_FULL_CORPUS_PARITY") != "1":
        files = files[::_CORPUS_SAMPLE_STRIDE]
    return [pytest.param(fp, id=f"{enc}-{lang}/{fp.name}") for enc, lang, fp in files]


@pytest.mark.parametrize("path", _corpus_params())
def test_pruning_contract_holds_on_corpus(path: Path):
    """Corpus pin of the pruning contract.

    A future rank correction whose trigger or reach outgrows
    ``postprocess.scoring_floor`` / ``postprocess.forced_encodings`` turns
    this red instead of surfacing as unexplained accuracy flips.  Scoring
    is capped at the same slice the orchestrator scores, so parity here is
    parity in production.
    """
    data = path.read_bytes()[:_STAT_SCORE_MAX_BYTES]
    candidates = get_candidates(EncodingEra.ALL)
    pruned = score_candidates(data, candidates)
    full = score_candidates(data, candidates, full_ranking=True)
    _assert_pruning_contract(pruned, full)


def test_split_variants_unknown_norm_never_prunes():
    """A variant whose norm is unknown gets an infinite upper bound.

    An infinite bound means the prescreen can never skip the variant, so an
    absent norm degrades to a full score instead of a silently wrong prune.
    """
    profile = BigramProfile("Bonjour tout le monde, voici du texte.".encode("cp1252"))
    norms = _get_model_norms()
    key = next(k for (_lang, _table, k) in get_enc_index()["cp1252"])
    saved = norms.pop(key)
    try:
        _mb, sb_entries = _split_variants((REGISTRY["cp1252"],), profile)
    finally:
        norms[key] = saved
    bounds = {entry[5]: entry[0] for entry in sb_entries}
    assert bounds[key] == float("inf")


def test_split_variants_zero_norm_bounds_at_zero():
    """A zero-norm model is bounded at 0.0 instead of dividing by zero.

    ``score_with_profile`` returns 0.0 for such a model, so the bound must
    match rather than raise ``ZeroDivisionError``.
    """
    profile = BigramProfile("Bonjour tout le monde, voici du texte.".encode("cp1252"))
    norms = _get_model_norms()
    key = next(k for (_lang, _table, k) in get_enc_index()["cp1252"])
    saved = norms[key]
    norms[key] = 0.0
    try:
        _mb, sb_entries = _split_variants((REGISTRY["cp1252"],), profile)
    finally:
        norms[key] = saved
    bounds = {entry[5]: entry[0] for entry in sb_entries}
    assert bounds[key] == 0.0


def test_coverage_factor_is_a_power_of_coverage() -> None:
    """German rows read as MacTurkish: a higher cosine, most bigrams unseen."""
    data = "Jürgen;Größe;Hauptstraße 5;München".encode("cp1252")
    profile = BigramProfile(data)
    index = get_enc_index()
    scores = {}
    for encoding, language in (("cp1252", "de"), ("mac-turkish", "tr")):
        table, key = next((t, k) for lang, t, k in index[encoding] if lang == language)
        cosine = score_with_profile(profile, table, key)
        coverage = coverage_with_profile(profile, table)
        factor = statistical_mod._coverage_factor(profile, table)
        assert factor == pytest.approx(coverage**1.5)
        covered = cosine * factor
        scores[encoding] = (covered, coverage)
    assert scores["cp1252"][1] > scores["mac-turkish"][1]
    assert scores["cp1252"][0] > scores["mac-turkish"][0]


def test_coverage_factor_is_one_without_evidence() -> None:
    profile = BigramProfile(b"plain ascii text with no high bytes")
    _, table, _key = get_enc_index()["cp1252"][0]
    assert statistical_mod._coverage_factor(profile, table) == 1.0


def test_keep_dead_heats_raises_a_cosine_tie_to_the_top_score() -> None:
    """Coverage does not separate encodings whose cosines are a dead heat."""
    scores = [0.300, 0.290, 0.280, 0.100]
    cosines = [0.40000, 0.40002, 0.39995, 0.35000]
    kept = statistical_mod._keep_dead_heats(scores, cosines)
    assert kept[0] == 0.300
    assert kept[1] == pytest.approx(0.300)
    assert kept[2] == pytest.approx(0.300 - 0.00007)
    assert kept[3] == 0.100
    assert max(kept) == 0.300


def test_keep_dead_heats_skips_an_encoding_coverage_put_far_behind() -> None:
    """A cosine tie that coverage separated by more than a sliver stands."""
    scores = [0.300, 0.290, 0.100]
    assert statistical_mod._keep_dead_heats(scores, [0.4, 0.3, 0.4]) is scores


def test_keep_dead_heats_never_lowers_a_score() -> None:
    kept = statistical_mod._keep_dead_heats([0.3, 0.29999], [0.4, 0.39995])
    assert kept == [0.3, 0.29999]


def test_keep_dead_heats_leaves_decided_rankings_alone() -> None:
    scores = [0.2, 0.3, 0.1]
    assert statistical_mod._keep_dead_heats(scores, [0.5, 0.31, 0.45]) is scores
    assert statistical_mod._keep_dead_heats([0.2], [0.5]) == [0.2]
    assert statistical_mod._keep_dead_heats([], []) == []
    assert statistical_mod._keep_dead_heats([0.0], [0.0]) == [0.0]


def test_pruned_and_full_scoring_agree_on_a_cosine_dead_heat() -> None:
    """One capital in long ASCII text: both paths keep the heat for postprocess."""
    sentence = (
        b"This is a mostly ASCII file with plain sentences that go on "
        b"and on, describing nothing in particular, just filling space "
        b"the way source files and configuration files usually do. "
    )
    data = sentence * 6 + b"by \xc9tienne. " + sentence * 6
    candidates = tuple(
        REGISTRY[name] for name in ("cp1252", "mac-roman", "iso8859-1", "cp850")
    )
    profile = BigramProfile(data)
    full = {n: s for n, s, _ in statistical_mod._score_all(candidates, profile)}
    pruned = {n: s for n, s, _ in statistical_mod._score_pruned(candidates, profile)}
    assert full == pruned
    assert abs(full["cp1252"] - full["mac-roman"]) <= 1e-4


@_replaces_the_model_index
def test_score_all_takes_the_variant_that_covers_the_input(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The best variant is chosen after coverage, not by cosine alone."""
    profile = BigramProfile(b"a\xe9b\xe8c")
    knows_one = bytearray(65536)
    knows_one[profile.cov_idx[0]] = 255
    knows_all = bytearray(65536)
    for idx in profile.cov_idx:
        knows_all[idx] = 100
    monkeypatch.setattr(
        statistical_mod,
        "get_enc_index",
        lambda: {
            "cp1252": [
                ("xx", bytes(knows_one), "xx/test"),
                ("yy", bytes(knows_all), "yy/test"),
            ]
        },
    )
    scores = statistical_mod._score_all((REGISTRY["cp1252"],), profile)
    assert [(name, lang) for name, _, lang in scores] == [("cp1252", "yy")]


@_replaces_the_model_index
def test_score_all_skips_encodings_without_a_scoring_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    profile = BigramProfile(b"a\xe9b")
    monkeypatch.setattr(
        statistical_mod,
        "get_enc_index",
        lambda: {"cp1252": [("xx", bytes(65536), "xx/test")]},
    )
    candidates = (REGISTRY["cp1252"], REGISTRY["cp1251"])
    assert statistical_mod._score_all(candidates, profile) == []
