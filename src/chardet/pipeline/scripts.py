"""Which Unicode scripts go together in one word."""

from __future__ import annotations

import functools

from chardet._unicode_scripts import BMP_SCRIPT_RUNS, SCRIPTS

# Scripts that are written together, from UTS #39: the augmented script
# sets of section 5.1 (Han with kana is Japanese, Han with Bopomofo is
# Chinese, Han with Hangul is Korean), plus Latin in each of the three,
# which is what the Highly Restrictive level of section 5.2 allows.
# East Asian text is full of Latin.  Each script joins the named sets
# beside its own, so a run of Han and Hiragana still shares one.
_AUGMENTED_SCRIPT_SETS: dict[str, tuple[str, ...]] = {
    "Latin": ("Hanb", "Jpan", "Kore"),
    "Han": ("Hanb", "Jpan", "Kore"),
    "Bopomofo": ("Hanb",),
    "Hiragana": ("Jpan",),
    "Katakana": ("Jpan",),
    "Hangul": ("Kore",),
}

# Scripts every script is written with: punctuation, digits, symbols, and
# combining marks.
_SHARED_SCRIPTS: frozenset[str] = frozenset({"Common", "Inherited"})


@functools.cache
def script_sets() -> tuple[bytes, tuple[int, ...]]:
    """Build the lookup that tells whether characters are written together.

    Returns the script index of each UTF-16 code unit, and for each script
    index the script sets it belongs to as a bit mask.  Two characters go
    together if their masks share a bit.

    The mask is -1, which shares a bit with every script, for units that carry
    no script evidence: punctuation, digits, combining marks, all of ASCII,
    which is mixed into text of every script, and surrogates, whose pairing is
    the caller's to check.  It is 0 for ``Unknown``: unassigned, private-use,
    and noncharacter code points.
    """
    virtual: dict[str, int] = {}
    for names in _AUGMENTED_SCRIPT_SETS.values():
        for name in names:
            virtual.setdefault(name, len(SCRIPTS) + len(virtual))
    masks: list[int] = []
    for i, name in enumerate(SCRIPTS):
        if name == "Unknown":
            masks.append(0)
        elif name in _SHARED_SCRIPTS:
            masks.append(-1)
        else:
            mask = 1 << i
            for extra in _AUGMENTED_SCRIPT_SETS.get(name, ()):
                mask |= 1 << virtual[extra]
            masks.append(mask)
    shared = SCRIPTS.index("Common")
    units = bytearray(0x10000)
    for j, (first, script) in enumerate(BMP_SCRIPT_RUNS):
        end = BMP_SCRIPT_RUNS[j + 1][0] if j + 1 < len(BMP_SCRIPT_RUNS) else 0x10000
        units[first:end] = bytes([script]) * (end - first)
    units[0x00:0x80] = bytes([shared]) * 0x80
    units[0xD800:0xE000] = bytes([shared]) * 0x800
    return bytes(units), tuple(masks)
