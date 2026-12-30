# Wrong characters are two exceptions, not a rule

chardet promises that the encoding name it reports decodes the examined bytes. It does not promise that the name gives the right characters. That gap matters for two encodings, where Python has a pair of codecs that both decode the same bytes to different text:

- **Big5.** Python's `big5` and `big5hkscs` disagree on 243 byte pairs, among them the circled digits and kana. The pipeline validates `big5hkscs` and used to report `Big5` regardless. `Big5` is now reported only when both codecs give the same text (#483).
- **Shift_JIS.** Python's `shift_jis_2004` reads 0x5C as a yen sign and 0x7E as an overline. The default display name `SHIFT_JIS` resolves to a codec that reads both as ASCII, so default callers were fine. With `compat_names=False`, data that holds a real backslash or tilde is now reported as `cp932` when that decodes it.

`prefer_superset` has one more, because it swaps the codec on purpose:

- **EUC-KR.** Python's `euc_kr` writes the Hangul syllables missing from KS X 1001, like 똠, as a filler (0xA4 0xD4) and three jamo. `cp949` reads those as four characters. With `prefer_superset=True`, such data keeps the name `EUC-KR` (#525).

Resist folding these into one rule. Both obvious ones break something:

- **"The display name must read the data the way the detected codec does"** is right for Big5 and backwards for Shift_JIS, where the detected codec is the one that garbles the text. It would hand default callers `shift_jis_2004` and turn `C:\DOS` into `C:¥DOS`.
- **"Report the name that reads the data the way browsers do"** is right for Big5, but browsers read `shift_jis` as Windows-31J. It would rename nearly every declared Shift_JIS page from `SHIFT_JIS` to `CP932` by default. #476 did a version of this: 24 corpus files changed name, though the old name already read their backslashes correctly.

## The cost for Big5

The bytes do not say which Big5 layout the writer used. Text written with Python's own `big5` codec, or with macOS `iconv -t BIG5`, puts `①②③` at different bytes than the web's Big5 does. Those files used to read correctly under `Big5` and now read wrongly under `big5hkscs`. We follow the WHATWG layout because `big5hkscs` agrees with it on every disputed pair, and a test pins that choice.
