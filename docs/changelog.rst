Changelog
=========

.. note::

   Entries marked "via Claude" were developed with
   `Claude Code <https://claude.ai/code>`_.
   Dan directed the design, reviewed all output, and takes responsibility for
   the result. Unmarked entries by Dan were written without AI assistance.

Unreleased
----------

**Features:**

- ``mime_type`` now names 22 more kinds of binary file.  They include old
  Office files, Debian and RPM packages, Cabinet and LZ4 archives, HDF5,
  NumPy, GGUF, pcap, JPEG 2000, WMV and WMA, FLV, Mac icons, and font
  collections.  See :doc:`supported-mime-types` for the full list.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#500 <https://github.com/chardet/chardet/pull/500>`_)

**Improvements:**

- A closed ``UniversalDetector`` no longer keeps a copy of its input, up to
  200 KB by default.
  (`Yoshihito Shinnaka <https://github.com/lkjsxc>`_,
  `#506 <https://github.com/chardet/chardet/pull/506>`_)
- The file signature check is more than twice as fast on text, which saves
  less than 1% of a ``detect()`` call.  Adding a signature no longer slows
  it down for files that start with a different byte.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#508 <https://github.com/chardet/chardet/pull/508>`_)
- The first ``detect()`` call on ASCII or UTF-8 text is more than twice as
  fast and uses over 20 MB less memory.  Each language model is now unpacked
  when it is first needed, instead of all of them at once.
  (`IgorReszczynski <https://github.com/IgorReszczynski>`_,
  `#550 <https://github.com/chardet/chardet/pull/550>`_)

**Bug Fixes:**

- Terminal output with colors or links, like a CI log or ``grep --color``,
  is now text.  The escape codes used to make ASCII and legacy-encoded
  output come back as ``application/octet-stream``.
  (`baimo <https://github.com/baimocn>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#501 <https://github.com/chardet/chardet/pull/501>`_)
- Colored terminal output that starts with ``ID3``, ``MZ``, or another short
  file signature is no longer mistaken for that kind of file.
  (`daTuzzo <https://github.com/daTuzzo>`_,
  `#531 <https://github.com/chardet/chardet/pull/531>`_)
- Text that starts with ``GIF89a``, ``%PDF-``, ``bplist00``, or another
  longer file signature, like notes about a file format, is no longer
  mistaken for that kind of file.
  (`nxn3232-svg <https://github.com/nxn3232-svg>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#549 <https://github.com/chardet/chardet/pull/549>`_)
- Manual pages saved to a file, and other text that uses backspaces for bold
  or underline, are text again instead of ``application/octet-stream``.
  (`Himavanth Karpurapu <https://github.com/himavanthkar>`_,
  `#533 <https://github.com/chardet/chardet/pull/533>`_)
- Text that ends in Ctrl-Z, the end-of-file mark in old DOS files, is no
  longer mistaken for binary, and plain ASCII files with one are ``ascii``.
  (`BASIL K AJI <https://github.com/basil-k-aji-dev>`_,
  `#555 <https://github.com/chardet/chardet/pull/555>`_)
- Small binary files, such as short zlib streams and tiny images, come back
  as UTF-16 text much less often.  Text that changes script in the middle of
  words the way random bytes do no longer counts as UTF-16.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#562 <https://github.com/chardet/chardet/pull/562>`_)
- Small gzip files no longer come back as UTF-16 text.  Their null bytes
  could pass for UTF-16, as ``hello world`` compressed with ``gzip`` did.
  (`Mark Colley <https://github.com/M-Colley>`_,
  `#502 <https://github.com/chardet/chardet/pull/502>`_)
- JavaScript source maps no longer come back as UTF-7.  A ``+`` in their
  ``mappings`` could pass for the start of a UTF-7 character, which
  happened to about 1 in 440 real ones.
  (`Himavanth Karpurapu <https://github.com/himavanthkar>`_,
  `#515 <https://github.com/chardet/chardet/pull/515>`_)
- ``SIP+D2U`` in a DNS zone file no longer makes the file come back as
  UTF-7.
  (`Himavanth Karpurapu <https://github.com/himavanthkar>`_,
  `#517 <https://github.com/chardet/chardet/pull/517>`_)
- Small ``.ico`` files no longer come back as UTF-16 text, and neither does
  the start of a TrueType font or icon.
  (`JING Huihao <https://github.com/Egbertjing>`_,
  `#510 <https://github.com/chardet/chardet/pull/510>`_)
- Small pickles, PCX images, and other binary files with zero-filled fields
  no longer come back as UTF-16 text.
  (`menttii <https://github.com/menttii>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#536 <https://github.com/chardet/chardet/pull/536>`_)
- Binary property lists, compiled gettext catalogs (``.mo``), static
  libraries, and ``.nib`` files no longer come back as text.  Their null
  bytes could pass for UTF-16.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#500 <https://github.com/chardet/chardet/pull/500>`_)
- ``chardetect`` no longer prints a ``BrokenPipeError`` when the program
  reading its output stops early, as in ``chardetect *.txt | head``.  It
  exits with status 1 instead.
  (`RayT <https://github.com/Jelly-RayTian>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#492 <https://github.com/chardet/chardet/pull/492>`_)
- ``chardetect -i ""`` and ``chardetect -x ""`` now fail with an error.  An
  empty value used to turn the filter off without saying so.  A script with
  nothing to filter should leave the option out.
  (`daTuzzo <https://github.com/daTuzzo>`_,
  `#513 <https://github.com/chardet/chardet/pull/513>`_)
- ``chardetect`` now escapes control characters in file names, so a newline
  or ESC in a name can't fake a line of output.
  (`Antoni Arliando <https://github.com/Antoniarliando1>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#519 <https://github.com/chardet/chardet/pull/519>`_)
- Passing one name instead of a list, as in
  ``include_encodings="utf-8"``, now raises a ``ValueError`` that says so
  and shows the list to pass.  The old error complained about an unknown
  encoding named ``'u'``.
  (`RayT <https://github.com/Jelly-RayTian>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#491 <https://github.com/chardet/chardet/pull/491>`_)
- An ``encoding_era`` that selects no era, such as ``EncodingEra(0)``, now
  raises ``ValueError``.  It used to return ``None`` for every input.
  (`baimo <https://github.com/baimocn>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#542 <https://github.com/chardet/chardet/pull/542>`_)
- ``detect()`` and ``detect_all()`` now raise ``TypeError`` for an int.
  ``detect(123)`` used to make up 123 null bytes and call them binary.
  (`baimo <https://github.com/baimocn>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#520 <https://github.com/chardet/chardet/pull/520>`_)
- ``UniversalDetector.feed()`` now says it expected a bytes-like object when
  given an int, a string, or ``None``.
  (`baimo <https://github.com/baimocn>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#532 <https://github.com/chardet/chardet/pull/532>`_)
- ``UniversalDetector`` now stops at ``max_bytes`` for buffers with items
  wider than one byte, like a 16-bit array.  It used to count items instead
  of bytes, so it kept too much.
  (`Salaheddine Naslouby <https://github.com/naslouby-salahe>`_,
  `#548 <https://github.com/chardet/chardet/pull/548>`_)
- ``UniversalDetector.feed()`` no longer raises ``ValueError`` for a NumPy
  array once it has read ``max_bytes``, and an empty buffer fed then no
  longer counts as cut-off input.
  (`XuJian <https://github.com/xujiantop-crypto>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#557 <https://github.com/chardet/chardet/pull/557>`_)
- ``no_match_encoding="shift_jis"`` now comes back as ``SHIFT_JIS`` when
  nothing fits, instead of ``shift_jis_2004``.  The same goes for
  ``euc-jp``, ``big5``, and ``iso-2022-jp``.
  (`daTuzzo <https://github.com/daTuzzo>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#514 <https://github.com/chardet/chardet/pull/514>`_)
- With ``prefer_superset=True``, EUC-KR text keeps its name when CP949
  would split a syllable such as 똠.
  (`waya <https://github.com/wycoding>`_,
  `#525 <https://github.com/chardet/chardet/pull/525>`_)
- Short Japanese text written mostly in kana, like ありがとうございます, no
  longer comes back as EBCDIC or a DOS code page.
  (`moon <https://github.com/gunU01>`_,
  `#530 <https://github.com/chardet/chardet/pull/530>`_)
- Japanese text in half-width katakana, like bank transfer files and name
  readings, is now ``CP932`` or ``shift_jis_2004`` once it has a few words.
  It used to come back as Cyrillic or Chinese.
  (`neconeco0306 <https://github.com/neconeco0306>`_,
  `#558 <https://github.com/chardet/chardet/pull/558>`_)
- Files that start with 16 KB or more of plain ASCII, like an SQL dump or a
  log, now get an encoding that fits the text after it, if that text has
  enough different non-ASCII characters.  Russian text in ``windows-1251``
  could come back as ``ISO-8859-13``.
  (`Andrej Lisal <https://github.com/andrejlisal>`_,
  `#547 <https://github.com/chardet/chardet/pull/547>`_)
- ASCII text with form feeds or vertical tabs is ``ascii`` again.  A plain
  text RFC, with a form feed at each page break, came back as
  ``Windows-1252`` at very low confidence.
  (`Kaushik <https://github.com/cosmoh8sgrass>`_,
  `#496 <https://github.com/chardet/chardet/pull/496>`_)
- A TAR archive or PDF that holds ISO-2022, HZ-GB-2312, or UTF-7 text is
  now reported as ``application/x-tar`` or ``application/pdf``.  It used
  to come back as the text inside it.
  (`Esteve Castells <https://github.com/estevecastells>`_,
  `#497 <https://github.com/chardet/chardet/pull/497>`_)
- Matroska files (``.mkv`` and ``.mka``) are now ``video/x-matroska``
  instead of ``video/webm``.
  (`Mark Colley <https://github.com/M-Colley>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#494 <https://github.com/chardet/chardet/pull/494>`_)
- Ogg files with a Theora stream are now ``video/ogg`` instead of
  ``audio/ogg``.
  (`Mark Colley <https://github.com/M-Colley>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#495 <https://github.com/chardet/chardet/pull/495>`_)
- Canon CR3 photos are now ``image/x-canon-cr3`` instead of
  ``video/mp4``.
  (`Mark Colley <https://github.com/M-Colley>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#503 <https://github.com/chardet/chardet/pull/503>`_)
- 3GP and 3G2 videos are now ``video/3gpp`` and ``video/3gpp2`` instead of
  ``video/mp4``.
  (`Salaheddine Naslouby <https://github.com/naslouby-salahe>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#507 <https://github.com/chardet/chardet/pull/507>`_)
- HEIC and HEIF image sequences are now ``image/heic-sequence`` and
  ``image/heif-sequence``, instead of ``video/mp4`` or ``image/heif``.
  Photos with the rarer ``heim``, ``heis``, and ``mif2`` brands are no
  longer ``video/mp4`` either.
  (`Hussain Ali <https://github.com/hussain301>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#516 <https://github.com/chardet/chardet/pull/516>`_)
- OpenDocument templates (``.ott``, ``.ots``, ``.otp``, and ``.otg``) now
  have their own MIME types instead of ``application/zip``.
  (`过冰客 <https://github.com/guobingke>`_,
  `#518 <https://github.com/chardet/chardet/pull/518>`_)
- The remaining OpenDocument types, such as charts, formulas, and databases,
  now have their own MIME types instead of ``application/zip``.
  (`过冰客 <https://github.com/guobingke>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#537 <https://github.com/chardet/chardet/pull/537>`_)
- OpenDocument and EPUB files written to a pipe no longer come back as
  ``application/zip``.
  (`404rez <https://github.com/404rez>`_,
  `#521 <https://github.com/chardet/chardet/pull/521>`_)
- RF64 recordings, the kind of WAV file used past 4 GB, are now
  ``audio/wav`` instead of ``application/octet-stream``.
  (`waya <https://github.com/wycoding>`_,
  `#505 <https://github.com/chardet/chardet/pull/505>`_)
- BigTIFF files, the kind used for images over 4 GB, are now
  ``image/tiff`` instead of ``application/octet-stream``.
  (`baimo <https://github.com/baimocn>`_,
  `#499 <https://github.com/chardet/chardet/pull/499>`_)
- OpenEXR images, the HDR format used in film and visual effects, are now
  ``image/x-exr`` instead of ``application/octet-stream``.
  (`baimo <https://github.com/baimocn>`_,
  `#511 <https://github.com/chardet/chardet/pull/511>`_)
- Binary glTF models (``.glb``) are now ``model/gltf-binary``.
  (`jinshanshan1237 <https://github.com/jinshanshan1237>`_,
  `#522 <https://github.com/chardet/chardet/pull/522>`_)
- DICOM medical images (``.dcm``) are now ``application/dicom``.  Many used
  to come back as UTF-16 text, and most others as
  ``application/octet-stream``.
  (`Nohin Tafsir Rafi <https://github.com/rafixbo>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#527 <https://github.com/chardet/chardet/pull/527>`_)
- Blender files (``.blend``) are now ``application/x-blender`` instead of
  ``application/octet-stream``.
  (`Khanhduy203 <https://github.com/Khanhduy203>`_,
  `#535 <https://github.com/chardet/chardet/pull/535>`_)
- MATLAB files (``.mat``) are now ``application/x-matlab-data``.  Many used
  to come back as UTF-16 text.
  (`FranciscoDanielMunguiaZertuche <https://github.com/FranciscoDanielMunguiaZertuche>`_,
  `#539 <https://github.com/chardet/chardet/pull/539>`_)
- Compiled time zone files are now ``application/tzif``, and ICC color
  profiles are ``application/vnd.iccprofile``.
  (`FranciscoDanielMunguiaZertuche <https://github.com/FranciscoDanielMunguiaZertuche>`_,
  `#540 <https://github.com/chardet/chardet/pull/540>`_)
- Classic NetCDF files are now ``application/x-netcdf`` instead of
  ``application/octet-stream``.
  (`linhongyu510 <https://github.com/linhongyu510>`_,
  `#551 <https://github.com/chardet/chardet/pull/551>`_)
- KTX and KTX2 textures are now ``image/ktx`` and ``image/ktx2`` instead of
  ``application/octet-stream``.
  (`XuJian <https://github.com/xujiantop-crypto>`_,
  `#552 <https://github.com/chardet/chardet/pull/552>`_)
- DirectDraw Surface textures (``.dds``) are now ``image/vnd.ms-dds``.  They
  used to come back as ``application/octet-stream``, or sometimes as text.
  (`bishoe01 <https://github.com/bishoe01>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#553 <https://github.com/chardet/chardet/pull/553>`_)
- FITS files are now ``application/fits``.  One with no image data, or with
  only printable bytes, used to come back as ASCII text.
  (`James Durup <https://github.com/james8464>`_,
  `#554 <https://github.com/chardet/chardet/pull/554>`_)
- Framed Snappy files (``.sz``) are now ``application/x-snappy-framed``
  instead of ``application/octet-stream``.
  (`baimo <https://github.com/baimocn>`_,
  `#556 <https://github.com/chardet/chardet/pull/556>`_)
- QuickTime files with no ``ftyp`` box are now ``video/quicktime``,
  big-endian WAV files are ``audio/wav``, and TrueType fonts from old Macs
  are ``font/ttf``, instead of ``application/octet-stream``.  AVIF files with
  the compact ``mif3`` layout are ``image/avif`` instead of ``video/mp4``.
  PDFs that start with a byte order mark or white space are
  ``application/pdf``.  Some used to come back as text.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#561 <https://github.com/chardet/chardet/pull/561>`_)
- AAC, AC-3, and Enhanced AC-3 audio, DjVu documents, and zlib streams now
  have their own MIME types.  They used to come back as
  ``application/octet-stream`` or as UTF-16 text.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#563 <https://github.com/chardet/chardet/pull/563>`_)
- Microsoft Access databases are now ``application/x-msaccess`` instead of
  ``font/ttf``.
  (`Ahmed Maknoun <https://github.com/ahmedmaknoun-web>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#538 <https://github.com/chardet/chardet/pull/538>`_)
- MP3 files without an ID3 tag are now ``audio/mpeg``.  They used to come back
  as ``application/octet-stream``, or sometimes as UTF-16 text.
  (`Saifullah Fayyaz <https://github.com/SaifullahFayyaz12300>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#541 <https://github.com/chardet/chardet/pull/541>`_)
- Compiled Qt translations (``.qm``) are now
  ``application/x-qt-translation``.  Small ones used to come back as UTF-16
  text.
  (`firefly293 <https://github.com/firefly293>`_,
  `#545 <https://github.com/chardet/chardet/pull/545>`_)
- A ZIP with Python packages in a subfolder, like an AWS Lambda layer, no
  longer comes back as a wheel.
  (`Sangram More <https://github.com/metraflaxtech-png>`_,
  `#509 <https://github.com/chardet/chardet/pull/509>`_)
- Wheels and Office files with ZIP64 headers no longer come back as
  ``application/zip``.
  (`Sangram More <https://github.com/metraflaxtech-png>`_,
  `#523 <https://github.com/chardet/chardet/pull/523>`_)
- OpenDocument and EPUB files with a ZIP64 header on their ``mimetype``
  entry no longer come back as ``application/zip``.
  (`过冰客 <https://github.com/guobingke>`_,
  `#529 <https://github.com/chardet/chardet/pull/529>`_)
- Android library archives (``.aar``) are now ``application/zip`` instead of
  being reported as installable APKs.
  (`Khanhduy203 <https://github.com/Khanhduy203>`_,
  `#534 <https://github.com/chardet/chardet/pull/534>`_)
- Signed APKs that start with a JAR manifest are now
  ``application/vnd.android.package-archive`` instead of
  ``application/java-archive``.
  (`Ceylan Tao <https://github.com/Ceylan-T>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#543 <https://github.com/chardet/chardet/pull/543>`_)
- The first few bytes of an MP4, MOV, HEIC, or AVIF file are now enough
  to recognize it.  When the input ended inside the ``ftyp`` box, it could
  come back as UTF-16 text.
  (`baimo <https://github.com/baimocn>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#498 <https://github.com/chardet/chardet/pull/498>`_)
- A ``<!--`` inside a quoted attribute value, such as a page description,
  no longer hides the page's real charset declaration.
  (`Samina <https://github.com/Samin061>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#453 <https://github.com/chardet/chardet/pull/453>`_)
- Python files with CR-only line endings now follow the same rule as other
  files: a coding line counts only on line 1 or 2.  One after a blank first
  line used to be missed.
  (`tathankochi <https://github.com/tathankochi>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#524 <https://github.com/chardet/chardet/pull/524>`_)
- XML, HTML, CSS, and Python files that start with a byte order mark now
  get their own MIME type instead of ``text/plain``, as long as they declare
  an encoding.
  (`RahifMansoor <https://github.com/RahifMansoor>`_,
  `#526 <https://github.com/chardet/chardet/pull/526>`_)
- The test that checks UTF-7 decoding stays linear has much more room for
  timing noise.  It could fail on a correct build.
  (`c990china <https://github.com/c990china>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude;
  reported by `Marcel Telka <https://github.com/mtelka>`_,
  `#490 <https://github.com/chardet/chardet/issues/490>`_,
  `#493 <https://github.com/chardet/chardet/pull/493>`_)
- Compiled builds work with Visual Studio 2022 again.  The PyPI wheels were
  not affected.
  (`Jakov Smolić <https://github.com/jsmolic>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#544 <https://github.com/chardet/chardet/pull/544>`_)

7.8.0 (2026-12-23)
------------------

**Features:**

- ``chardetect`` has two new flags.  ``--prefer-superset`` reports a
  detected subset encoding under its Windows code page, like
  ``Windows-1253`` for ISO-8859-7 text, the same as
  ``prefer_superset=True`` in the Python API.  ``--no-compat-names``
  reports the raw Python codec name, like ``euc_jis_2004`` instead of
  ``EUC-JP``.  Output without the flags is unchanged.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#407 <https://github.com/chardet/chardet/pull/407>`_)
- ``no_match_encoding`` and ``empty_input_encoding`` now take ``None``,
  which returns ``encoding=None`` at confidence 0.0 for that case, as
  chardet 6 did.  ``None`` used to raise ``AttributeError`` on every
  call, even for input that never reached the fallback.  Any other
  value that is not a string, here or in ``include_encodings`` and
  ``exclude_encodings``, now raises the same ``ValueError`` as an
  unknown name.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude;
  reported by `Rahul <https://github.com/rahul05ranjan>`_,
  `#435 <https://github.com/chardet/chardet/issues/435>`_,
  `#442 <https://github.com/chardet/chardet/pull/442>`_)
- The ``@charset "...";`` rule at the start of a style sheet is now read
  as a charset declaration, and the MIME type is ``text/css``.  Short
  style sheets in a legacy encoding were often misread.  An ASCII sheet
  labeled ``utf-8`` now returns ``utf-8`` at 0.95 instead of ``ascii`` at
  1.0, as an HTML page with that label already did.
  (`Rion Hwang <https://github.com/RionHwang0>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#471 <https://github.com/chardet/chardet/pull/471>`_)

**Improvements:**

- Internal cleanup with no change to any result.  ``detect()``,
  ``detect_all()``, ``UniversalDetector``, and ``chardetect`` now share
  one ``DetectionRequest`` that validates the options, runs the
  pipeline, and applies the output names, instead of each spelling that
  out on its own.  ``EncodingInfo`` gained a ``superset`` field, so the
  registry is the one place that says which Windows code page stands in
  for an encoding.  ``UniversalDetector.result`` no longer re-checks the
  buffer on every read.  ADR-0007 has the reasoning.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#407 <https://github.com/chardet/chardet/pull/407>`_)

- The markup stage now owns the whole charset-declaration decision,
  and its parser (``iter_declarations``) can be tested on its own,
  without a window decode in the way.  A declared Shift_JIS or EUC-KR
  page costs one window decode instead of two.  A declaration that fails
  to decode the window is now checked once, however many times the page
  repeats it.  Each check reads the whole window, so 195
  ``<meta charset=euc-kr>`` tags in front of a 16 MiB window ending in a
  bad EUC-KR pair took 14s with ``max_bytes=len(data)``, and now take
  0.2s, about the same as without the tags.  No result changed.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude;
  `Samina <https://github.com/Samin061>`_,
  `#408 <https://github.com/chardet/chardet/pull/408>`_,
  `#411 <https://github.com/chardet/chardet/pull/411>`_)

- Short Ukrainian and Serbian text in cp866 gets the right language
  more often.  cp866 is a Russian code page, so writers of other
  Cyrillic languages typed something else for the letters it lacks, and
  the models had only seen the closest Russian letter.  One training
  document in four now uses the spellings found in FidoNet and Usenet
  archives instead: a Latin ``i`` for Ukrainian and Belarusian ``і``,
  and ``ль``, ``нь``, ``дж``, and a Latin ``h`` for Serbian ``љ``,
  ``њ``, ``џ``, and ``ћ``.  On held-out single sentences spelled that
  way, the language is right for 85.9% of Ukrainian (was 72.8%) and
  82.0% of Serbian (was 73.5%).  Only cp866 models changed: the four
  for Ukrainian, Belarusian, Serbian, and Macedonian, and one bigram
  in the Russian one.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#452 <https://github.com/chardet/chardet/pull/452>`_)
- The test data is closer to real legacy text.  670 files that were
  converted into an encoding lacking some of the language's letters
  now use the stand-in spellings writers of the time used, in place of
  the nearest available letter.  The published accuracy numbers are
  measured against the new files.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

**Performance:**

- A long base64 run after a ``+`` no longer makes the UTF-7 check
  quadratic.  The decoder never trimmed its bit buffer, so it grew as
  wide as the run and every step copied it again.  A 100,000-character
  run took about a second to check and now takes about 10 ms.
  (`Samina <https://github.com/Samin061>`_,
  `#409 <https://github.com/chardet/chardet/pull/409>`_)
- Training writes the IDF table faster.  It now quantizes only the
  bigrams that occur in some model instead of walking all 65,536
  indices, which took about 40% off the model round-trip workload
  measured in the PR.  The bytes written are identical, and
  ``detect()`` never builds this table, so detection speed is unchanged.
  (`Dex Hünter <https://github.com/dexhunter>`_,
  `#415 <https://github.com/chardet/chardet/pull/415>`_)
- Statistical scoring is faster on pure-Python installs under CPython
  3.12 and later.  The per-model dot products and pruning bounds now go
  through ``math.sumprod`` instead of one Python-level multiply per
  bigram.  Text that reaches that stage was detected about 1.5x faster
  in our runs on 3.12, 3.14, and free-threaded 3.14t.  Every score is
  identical.  Compiled wheels and PyPy take the same path as before.
  (`Dickson Wu <https://github.com/DicksonWu654>`_,
  `#429 <https://github.com/chardet/chardet/pull/429>`_)
- Pure-Python installs under CPython now count the byte pairs of longer
  inputs in C instead of a Python loop.  ``detect()`` was 11% to 28%
  faster across the six inputs timed in the PR.  No result changed.
  Compiled wheels and PyPy take the same path as before.
  (`Gal Be <https://github.com/g4lb>`_,
  `#461 <https://github.com/chardet/chardet/pull/461>`_)
- The UTF-16/32 stage now returns right away for input with no null
  byte, which is most input, and on pure-Python installs it counts
  nulls with slices instead of a loop.  Pure Python is about 1.35x
  faster on ASCII and 1.13x on UTF-16/32; compiled wheels save about 4%
  on short ASCII.  No result changed.
  (`Dickson Wu <https://github.com/DicksonWu654>`_,
  `#430 <https://github.com/chardet/chardet/pull/430>`_)
- The validity stage no longer decodes the window once per single-byte
  candidate.  A single-byte codec fails only on a byte it leaves
  undefined, so the stage looks for those bytes instead; codecs with
  more than 16 of them keep the decode, which is faster there.
  ``detect()`` on 200 KB of ISO-8859-1 went from 6.4 ms to 3.6 ms on the
  compiled build.  No result changed.
  (`Afonso Ribeiro <https://github.com/deadstrobe5>`_,
  `#431 <https://github.com/chardet/chardet/pull/431>`_)
- Pure-Python installs on CPython 3.10 and 3.11 no longer look up each
  model's bigram entries twice per candidate.  The coverage step now
  reuses what the cosine gathered, as it already did on 3.12 and
  later.  No result changed.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#448 <https://github.com/chardet/chardet/pull/448>`_)
- The UTF-7 check's test for an email address like
  ``user+detail@example.com`` now stops reading the domain's first
  label at 63 bytes, the longest a label can be.  It used to read on to
  the end of the input, once for every ``+`` ahead of the ``@``.  A
  crafted input that fills the default 200 KB window took 43.5 ms per
  ``detect()`` call on the compiled build and now takes 0.2 ms.
  (`Samina <https://github.com/Samin061>`_,
  `#454 <https://github.com/chardet/chardet/pull/454>`_)
- ``read_models``, which training uses to load ``models.bin``, now
  skips the zero entries instead of visiting all 65,536 in every
  table.  Loading the 353 shipped models went from 335 ms to 121 ms in
  our runs.  The result is identical, and ``detect()`` never calls it,
  so detection speed is unchanged.
  (`Dex Hünter <https://github.com/dexhunter>`_ via Aiden,
  `#463 <https://github.com/chardet/chardet/pull/463>`_)
- ``detect()`` and ``detect_all()`` no longer copy a whole ``bytearray``
  when ``max_bytes`` is smaller.  They copy only the part they examine.
  (`Muneer Alam <https://github.com/Muneer320>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#462 <https://github.com/chardet/chardet/pull/462>`_)

**Bug Fixes:**

- An XML declaration now counts only at the start of the document,
  where XML puts it and where browsers look for it.  A byte order
  mark, whitespace, and comments may still come first.  An
  ``<?xml encoding='shift_jis'?>`` further into the page, in an
  attribute value or a script string, used to override the page's own
  earlier ``<meta charset>`` and turn ``mime_type`` into ``text/xml``.
  An XHTML page with the declaration after its DOCTYPE now reports
  ``text/html``.
  (`Samina <https://github.com/Samin061>`_,
  `#427 <https://github.com/chardet/chardet/pull/427>`_)
- A ``<meta`` inside another tag's quoted attribute value is no longer
  read as a tag, as in browsers.
  ``<img alt="<meta charset=shift_jis " src="a.png">`` on a page with
  no declaration of its own used to come back as Shift_JIS at 0.95.
  (`Samina <https://github.com/Samin061>`_,
  `#444 <https://github.com/chardet/chardet/pull/444>`_)
- A valueless first attribute in an HTML meta tag now blocks later
  duplicates, just like an explicitly empty value. This prevents
  ``<meta charset charset=shift_jis>`` from adopting the later charset,
  and also applies to ``http-equiv``, ``content``, and ``name``.
  (`Nash Aschenbath <https://github.com/Aschenbath>`_ via Codex; reported by
  `Rajatendu Dey <https://github.com/Rajatendu1>`_,
  `#449 <https://github.com/chardet/chardet/issues/449>`_,
  `#450 <https://github.com/chardet/chardet/pull/450>`_)

- HP-Roman8 text whose only non-ASCII characters are guillemets or an
  em dash is no longer reported as Windows-1252.  ``«Mamm»`` came back
  as ``ûMammý``.  The rule that demotes HP-Roman8 when the input has
  none of its telltale bytes only counted letters, so punctuation was
  never weighed.  Those bytes now go to the same arbitration the
  letters get, and HP-Roman8 stays only if it wins.  On held-out
  HP-Roman8 sentences with only typographic marks, 106 of 141 are now
  right, up from none, and no held-out Windows-1252 or ISO-8859-1
  sample changed.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#447 <https://github.com/chardet/chardet/pull/447>`_)
- Short Windows-1252 text is no longer reported as MacTurkish or CP862.
  A few rows of German names, or a line with a euro sign, could lose to
  an encoding whose model matched one byte pair strongly and had never
  seen the rest.  The statistical stage only rewarded matches, so the
  pairs a model had never seen cost it nothing.  A candidate's score is
  now scaled down by the share of the input's weight that falls on
  non-ASCII byte pairs its model has never seen.  The bigram models are
  also retrained on text where one document in four uses its language's
  own quotation marks, curly apostrophes, en dashes, and ellipses, so
  the Windows and Mac models know the punctuation real documents use.
  On held-out text (Tatoeba sentences and the Universal Declaration of
  Human Rights, neither used in training) short inputs detected right
  went from 93.7% to 96.6% and from 98.3% to 99.0%, and text whose only
  non-ASCII characters are typographic marks from 66.5% to 78.1%.
  Confidence values for statistical results are lower than before on
  inputs with pairs the winning model has not seen, and the reported
  language follows the model that wins after the scaling.  Thanks to
  `jayhemnani9910 <https://github.com/jayhemnani9910>`_ for the report.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#434 <https://github.com/chardet/chardet/issues/434>`_,
  `#445 <https://github.com/chardet/chardet/pull/445>`_)
- The warning for an excluded ``no_match_encoding`` now points at the
  caller's line when the fallback is reached past the evidence cap.  It
  used to name ``chardet/__init__.py`` on that one path.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#407 <https://github.com/chardet/chardet/pull/407>`_)
- Charset names Python has no codec for no longer pile up in the
  standard library's codec cache.  ``lookup_encoding`` handed every
  unknown name from untrusted markup to ``codecs.lookup``, which keeps
  each miss for the life of the process before Python 3.13.13 and
  3.14.4, so the 1024-entry cap from 7.7.0 did not bound memory.  Names
  the standard library cannot resolve now stop before reaching it.
  (`Samina <https://github.com/Samin061>`_,
  `#410 <https://github.com/chardet/chardet/pull/410>`_)
- BOM-less UTF-16 with emoji or other characters outside the BMP no
  longer comes back byte-swapped, or as binary, when the 4 KB sample or
  the end of a short input cuts a surrogate pair in half.
  (`nk-batman21 <https://github.com/nk-batman21>`_,
  `#412 <https://github.com/chardet/chardet/pull/412>`_)
- ``prefer_superset=True`` now stays inside the requested
  ``encoding_era``, the way it already stayed inside
  ``include_encodings`` and ``exclude_encodings``.  Russian ISO-8859-5
  text detected with ``encoding_era=EncodingEra.LEGACY_ISO`` used to
  come back as Windows-1251, which is not in that era.
  (`Spicy Shark <https://github.com/spicysharkco>`_,
  `#414 <https://github.com/chardet/chardet/pull/414>`_)
- Otherwise valid UTF-8 that ends in bytes no continuation could
  complete, like ``F0 41`` or ``E3 FF``, no longer comes back as UTF-8 at
  0.99, beating any charset declaration and then failing the caller's
  own decode.  A final sequence is tolerated only when more bytes could
  finish it, and the surrogate prefix ``ED A0``..``ED BF`` is rejected
  on CPython and PyPy alike.
  (`Samina <https://github.com/Samin061>`_;
  `Asım Mirza Çiftler <https://github.com/Asimmirzac>`_,
  `#416 <https://github.com/chardet/chardet/pull/416>`_,
  `#470 <https://github.com/chardet/chardet/pull/470>`_)
- A ``utf-7`` or ``hz-gb-2312`` label in ``<meta charset>``, an
  http-equiv content type, ``<?xml encoding>``, or a PEP 263 coding
  cookie is now ignored, as browsers ignore it.  A page declaring UTF-7
  over a body like ``+ADw-script+AD4-`` used to get UTF-7 at 0.95, and
  decoding with that answer turned inert text into a ``<script>`` tag.
  Real UTF-7 and HZ streams are still found by the escape stage.
  (`Samina <https://github.com/Samin061>`_,
  `#420 <https://github.com/chardet/chardet/pull/420>`_)
- A page whose charset declaration decodes it is no longer reported as
  UTF-7 when the UTF-7 reading would add markup the declared reading
  does not have.  ``<meta charset="utf-8">`` over a body holding
  ``+ADwAcwBjAHIAaQBwAHQAPg-`` used to get UTF-7 at 0.95, and decoding
  with that answer turned inert text into a ``<script>`` tag; the
  declaration now stands, as it does in every browser.  Undeclared
  UTF-7 is unchanged.
  (`Samina <https://github.com/Samin061>`_,
  `#419 <https://github.com/chardet/chardet/pull/419>`_)
- A charset declaration that decodes the page now beats every escape
  sequence answer: UTF-7 (with or without the ``+/v8-`` signature),
  HZ-GB-2312, and ISO-2022-JP/KR.  Escape sequences are ASCII bytes
  that any page can hold, so the declaration is the better evidence.
  #419 above did this only for a UTF-7 reading that added markup.  A
  page that declares an ISO-2022 name still gets the variant its escape
  sequences call for, and pages with no declaration are unchanged.  The
  cost: UTF-7, HZ, or ISO-2022 text under a wrong declaration now gets
  the declared name.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#438 <https://github.com/chardet/chardet/pull/438>`_)
- A ``<!-- -->`` comment no longer joins the text on either side of it
  into a charset declaration.  ``<me<!-- -->ta charset="cp1251">`` over
  ASCII text used to get Windows-1251 at 0.95, though the page has no
  meta tag, and that made-up declaration beat any real one after it.
  A comment before a declaration or between its attributes still
  leaves it in place.
  (`Parijat Biswas <https://github.com/parijat1222q>`_,
  `#423 <https://github.com/chardet/chardet/pull/423>`_)
- ``prefer_superset=True`` no longer renames ISO-8859-2, -5, -6, -7, -8
  or -13 to a Windows code page.  Those were never supersets: Windows-1251
  reads 94 bytes differently from ISO-8859-5, so correctly detected
  Russian came back under a name that garbles it, and Arabic, Polish,
  Czech and Slovak text lost letters the same way.  For Hebrew the rename
  hid the storage order, since ISO-8859-8 is how visual-order text is
  told from logical-order Windows-1255.  The option now covers only the
  pairs browsers also merge: ASCII, ISO-8859-1, ISO-8859-9, TIS-620 and
  EUC-KR.  ``UniversalDetector.LEGACY_MAP`` loses the six entries.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude;
  `nk-batman21 <https://github.com/nk-batman21>`_,
  `#439 <https://github.com/chardet/chardet/pull/439>`_,
  `#426 <https://github.com/chardet/chardet/pull/426>`_)
- Text that starts with "BM" is no longer reported as a BMP image.
  ``detect(b"BMW 320i, 2019, 45000 km\n")`` used to return no encoding
  and ``image/bmp``.  A BMP now also needs a known DIB header size after
  its 14-byte file header, and a tar archive whose first member name
  starts with "BM" is a tar again.
  (`Enes Uygur <https://github.com/Enesuygurs>`_,
  `#424 <https://github.com/chardet/chardet/pull/424>`_)
- Text that starts with another short printable file signature, like
  ``MZ``, ``ID3``, ``BZh``, ``OTTO``, ``OggS`` or ``fLaC``, is no longer
  reported as binary.  An HTML page beginning with "MZ" used to come
  back as a Windows executable, and its charset declaration was never
  read.  Signatures of four printable bytes or fewer now count only when
  the first 64 bytes hold a control byte, as every real file in those
  formats does.
  (`Samina <https://github.com/Samin061>`_,
  `#437 <https://github.com/chardet/chardet/pull/437>`_)
- ``chardet.evaluation`` no longer counts a Windows code page as a
  correct answer for ISO-8859-2, -5, -6, -7, -8 or -13 text by name
  alone, matching the ``prefer_superset`` change above.  The Windows
  name still passes for a file both names decode to the same text.  30
  test-data files that were really Windows-1250, -1252, -1254 or -1255
  moved to the right directories.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#441 <https://github.com/chardet/chardet/pull/441>`_)
- ASCII with a ``+`` in it is far less often reported as UTF-7.  A
  shifted run now has to decode to text that shares a script, checked
  against a table generated from Unicode's ``Scripts.txt``, and a ``+``
  inside an email address like ``user+detail@example.com`` is never read
  as a shift.  ``qt6-webengine-6.8.2+dfsg/LICENSES/Qt-GPL-exception-1.0.txt``
  used to get UTF-7 at 0.95; its run decodes to Han, Hangul and Georgian
  letters and two code points that are not characters at all.  On
  40,000 real source paths under ``+dfsg``-style directories, false
  UTF-7 answers fell from 1,173 to 8, with no real UTF-7 lost in 49
  languages.  A run of one character is now judged by Unicode's list
  of Recommended Scripts, and by the national character sets for Han
  and Hangul, in place of a hand-picked list of ranges: ``WxH+X+Y`` and
  ``U+039A`` stay ASCII, and a lone Vietnamese letter like ``ệ`` is
  UTF-7.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude;
  `inchang-ing <https://github.com/inchang-ing>`_;
  reported by `Stefan Rehm <https://github.com/srehm>`_,
  `#432 <https://github.com/chardet/chardet/issues/432>`_,
  `#433 <https://github.com/chardet/chardet/pull/433>`_,
  `#443 <https://github.com/chardet/chardet/pull/443>`_)
- ``chardetect`` accepts ``-`` for stdin again, as chardet 6 did, so
  piped input can be mixed with files, as in
  ``cat a.txt | chardetect b.csv -``.  Since 7.0.0 it had tried to
  open a file named ``-``.  Use ``./-`` for a file that is really
  named that.
  (`Nash Aschenbath <https://github.com/Aschenbath>`_,
  `#457 <https://github.com/chardet/chardet/pull/457>`_)
- A ``<`` or ``>`` inside a ``<meta>`` tag's quoted attribute value no
  longer ends the tag.  A page with
  ``<meta name="description" content="<meta charset=shift_jis>">``
  ahead of its real declaration used to come back as SHIFT_JIS at
  0.95.  A tag also has to be named exactly ``meta`` now, so
  ``<meta-data charset=...>`` is not a declaration.
  (`Samina <https://github.com/Samin061>`_,
  `#456 <https://github.com/chardet/chardet/pull/456>`_)
- An EBCDIC label in a declaration that was read as ASCII is now
  ignored.  ``<meta charset="cp037">``, ``encoding="IBM037"`` in an XML
  prolog, or a ``# -*- coding: cp500 -*-`` cookie on an ASCII file used
  to come back as an EBCDIC code page at 0.95 and is now ASCII.  Markup
  the ASCII scans can read was not written in EBCDIC, so the label
  cannot be right.  A declaration in real EBCDIC markup is still
  honored.
  (`Samina <https://github.com/Samin061>`_,
  `#464 <https://github.com/chardet/chardet/pull/464>`_)
- Small PNG, GIF, and ZIP files are no longer reported as Chinese text.
  Since 7.5.1 the null bytes in such a file could pass for BOM-less
  UTF-16, so ``detect()`` returned ``utf-16-le`` or ``utf-16-be`` at 0.95.
  Of 4,334 different PNGs under 1 KB on one Mac, 518 came back that way,
  and now none do.  A file signature now beats the UTF-16 reading, except
  for the few signatures that text can also start with.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#484 <https://github.com/chardet/chardet/issues/484>`_,
  `#485 <https://github.com/chardet/chardet/pull/485>`_)
- BOM-less UTF-16 no longer comes back byte-swapped when the text has
  ASCII spaces, line breaks, or punctuation.  Greek, Thai, HTML, and
  compact JSON could all return the opposite byte order at 0.95, which
  decodes to Chinese or Korean mojibake.  This was also new in 7.5.1.
  (`m815 <https://github.com/marco8154>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#477 <https://github.com/chardet/chardet/pull/477>`_,
  `#488 <https://github.com/chardet/chardet/pull/488>`_)
- One accented file name in ``find -print0`` output no longer turns the
  whole list into UTF-16.  Null-separated text that is valid UTF-8 is now
  reported as ``utf-8``; before, only plain ASCII was recognized.
  (`Samina <https://github.com/Samin061>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#469 <https://github.com/chardet/chardet/pull/469>`_)
- Python's own names for the Japanese codecs, such as ``euc_jp`` and
  ``iso2022_jp``, now work in coding cookies, ``include_encodings``, and
  ``exclude_encodings``.  Only the hyphenated spellings used to, so a
  ``coding: euc_jp`` cookie was ignored and the filters raised
  ``ValueError``.
  (`Mark Colley <https://github.com/M-Colley>`_; first reported by
  `T Mohan Aditya <https://github.com/adityajai119>`_,
  `#465 <https://github.com/chardet/chardet/pull/465>`_,
  `#486 <https://github.com/chardet/chardet/issues/486>`_,
  `#487 <https://github.com/chardet/chardet/pull/487>`_)
- EPUB books whose ``META-INF/container.xml`` comes late in the archive
  are now ``application/epub+zip`` instead of ``application/zip``.  The
  first entry of an EPUB names the format, so chardet now reads that.  Of
  55 real books we tried, 25 were right before and all 55 are now.
  (`Chorispora <https://github.com/Chorispora>`_,
  `#482 <https://github.com/chardet/chardet/pull/482>`_)
- An empty ZIP archive is now ``application/zip``.
  (`Nash Aschenbath <https://github.com/Aschenbath>`_,
  `#458 <https://github.com/chardet/chardet/pull/458>`_)
- A ZIP is no longer reported as an APK, JAR, or EPUB because it holds a
  file like ``AndroidManifest.xml.bak``.  The whole name has to match.
  (`Nash Aschenbath <https://github.com/Aschenbath>`_,
  `#459 <https://github.com/chardet/chardet/pull/459>`_)
- A TAR archive whose first file is named something like ``MZreadme.txt``
  is no longer reported as a Windows executable.  A real executable,
  PDF, PNG, or ZIP with a TAR header written into it keeps its own type.
  (`Nash Aschenbath <https://github.com/Aschenbath>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#460 <https://github.com/chardet/chardet/pull/460>`_)
- A UTF-16 or UTF-32 coding cookie on a file read as ASCII is now
  ignored.  ``# -*- coding: utf-16-le -*-`` used to return ``utf-16-le``
  at 0.95 for plain ASCII source, which decodes to mojibake or not at
  all.
  (`Muhammad Abdullah Butt <https://github.com/1AbdullahButt>`_;
  `Samina <https://github.com/Samin061>`_,
  `#467 <https://github.com/chardet/chardet/pull/467>`_,
  `#478 <https://github.com/chardet/chardet/pull/478>`_)
- ``<meta charset="unicode">``, ``ucs-2``, and the other names browsers
  accept for UTF-16 now read as UTF-8 when the page itself is not UTF-16,
  as ``utf-16`` already did.
  (`Rion Hwang <https://github.com/RionHwang0>`_,
  `#472 <https://github.com/chardet/chardet/pull/472>`_)
- ISO-2022-JP-2 text is now detected when it holds only Chinese, Korean,
  or accented Latin and Greek characters.  Half of the old Emacs files we
  tried were affected.  The language is ``zh`` or ``ko`` when only that
  character set is used.  UTF-8 text with terminal color codes is also no
  longer mistaken for ISO-2022.
  (`Trần Hoài Phú <https://github.com/TranHoaiPhu>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#475 <https://github.com/chardet/chardet/pull/475>`_)
- ``~~{`` in ASCII text no longer starts an HZ-GB-2312 region.  ``~~`` is
  how HZ writes a plain tilde, so ``See ~~{key~~} for details.`` is ASCII.
  (`Trần Hoài Phú <https://github.com/TranHoaiPhu>`_,
  `#474 <https://github.com/chardet/chardet/pull/474>`_)
- Big5 text with circled digits, kana, or Cyrillic is now reported as
  ``big5hkscs`` when Python's ``big5`` codec would decode it to the wrong
  characters.  ``①②③`` used to read as ``ヾゝゞ``.  The cost: text written
  with Python's own ``big5`` codec puts those characters at other bytes,
  and now reads wrongly.  ADR-0008 has the reasoning.
  (`Samina <https://github.com/Samin061>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#483 <https://github.com/chardet/chardet/pull/483>`_)
- With ``compat_names=False``, Shift_JIS text that holds a backslash or
  tilde is now reported as ``cp932``.  It used to be ``shift_jis_2004``,
  whose Python codec turns ``C:\DOS`` into ``C:¥DOS``.  Default names are
  unchanged.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude; reported by
  `Samina <https://github.com/Samin061>`_,
  `#476 <https://github.com/chardet/chardet/pull/476>`_,
  `#489 <https://github.com/chardet/chardet/pull/489>`_)
- ``chardetect`` no longer stops with a traceback when a filename cannot
  be printed in the terminal's encoding.  The characters it cannot print
  are escaped, and the rest of the files are still reported.
  (`JulioIglesia15 <https://github.com/JulioIglesia15>`_; reported by
  `milahu <https://github.com/milahu>`_,
  `#278 <https://github.com/chardet/chardet/issues/278>`_,
  `#481 <https://github.com/chardet/chardet/pull/481>`_)
- ``chardetect`` reports an error instead of a traceback when stdin is
  closed, as in ``chardetect - file.txt <&-``, and still handles the
  other files.
  (`JulioIglesia15 <https://github.com/JulioIglesia15>`_;
  `Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#479 <https://github.com/chardet/chardet/pull/479>`_)

**Documentation:**

- The benchmark and accuracy numbers in the docs and README are
  current for this release's code and test data, and every row of the
  historical table was re-measured on the current test suite.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#446 <https://github.com/chardet/chardet/pull/446>`_,
  `#451 <https://github.com/chardet/chardet/pull/451>`_)
- The speed comparisons against charset-normalizer and cchardet were
  too favorable to chardet and are corrected.
  ``scripts/compare_detectors.py`` timed several detectors at once,
  which slowed each by about 13%, and reused cached results for the
  others while chardet was timed alone.  Timed one at a time, chardet
  is 1.5x faster than charset-normalizer 3.5.2 in aggregate, not 1.7x,
  and cchardet is about 9% faster than chardet in aggregate, not level
  with it.  charset-normalizer 3.5.3 has since caught up, so chardet and
  charset-normalizer are now about the same speed overall.  The script
  now times one detector at a time.  Accuracy
  numbers were not affected.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

**Build:**

- Two new development scripts score ``detect()`` on text outside the
  test suite, so a scoring change can be judged without fitting it to
  the test data: ``scripts/short_input_scorecard.py`` (sentences from
  the training text) and ``scripts/heldout_scorecard.py`` (Tatoeba and
  the Universal Declaration of Human Rights).
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#445 <https://github.com/chardet/chardet/pull/445>`_)
- The test that checks the UTF-7 decode stays linear now compares two
  run lengths instead of using a one-second limit, which slow CI
  runners sometimes missed.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#421 <https://github.com/chardet/chardet/pull/421>`_)
- The test that checks each fast path beats statistical detection is
  now skipped when coverage traces with a Python function, as it does
  on free-threaded 3.13.  That tracer slows Python about 20x and cannot
  see work done in C, so the test failed when a change moved work into
  C and made detection faster.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#468 <https://github.com/chardet/chardet/pull/468>`_)
- Prebuilt mypyc wheels are now published for Windows ARM64, and CI
  runs the test suite there on Python 3.14.  Python 3.10 on ARM64
  Windows gets the pure-Python wheel instead, because mypy's ``librt``
  dependency has no wheel for that target.
  (`Harish RS <https://github.com/Harishmcw>`_,
  `#418 <https://github.com/chardet/chardet/pull/418>`_)

7.7.0 (2026-10-17)
------------------

**Features:**

- Added a ``-m``/``--mime-type`` flag to the ``chardetect`` CLI, which
  shows the detected MIME type next to the encoding, like ``file -i``.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#384 <https://github.com/chardet/chardet/issues/384>`_)

**Accuracy:**

- Visual-order Hebrew is now detected.  The ISO-8859-8 model trains on
  both bidi conventions, so 1990s visual-order pages come back as
  ISO-8859-8 while logical-order text still prefers Windows-1255.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- cp864 Arabic now trains on contextually shaped text in visual order,
  the way real cp864 systems stored it, instead of isolated letter
  forms in logical order.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

**Performance:**

- Raising ``max_bytes`` on large inputs no longer gets slow.  On the
  compiled build, ``detect(data, max_bytes=len(data))`` on 272 MiB takes
  about 0.23s for cp1252 and 0.56s for Shift_JIS, down from several
  seconds.  UTF-8 validation and a final decode of the winner still read
  the whole window, so the answer still decodes it.  The other stages
  stop at a 256 KB evidence cap, which sits above the default
  ``max_bytes``, so default calls are unchanged, and the default 200 KB
  cap is still the fastest path.  ADR-0006 has the design.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- The UTF-7 ``+`` scan is no longer quadratic on line-wrapped base64
  like PEM certificates, MIME attachments, and JWTs.  128 KiB of it went
  from 5.4 seconds to 1.2 milliseconds.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- A head full of unclosed ``<meta`` or ``<?xml`` tags no longer makes the
  markup scan quadratic, taking it from about 5 ms to about 20 µs.  A
  literal ``<`` inside an attribute value now hides that one tag.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- An EBCDIC ``charset=`` or ``encoding=`` followed by whitespace and no
  value no longer makes the declaration scan backtrack quadratically.
  A crafted 4 KB document used to cost ``detect()`` about 60 ms.
  (`Samina <https://github.com/Samin061>`_,
  `#403 <https://github.com/chardet/chardet/pull/403>`_)
- The pure-Python install on CPython scores bigram models with
  ``operator.itemgetter`` instead of a Python loop, making ``detect()``
  about 1.25x faster and ``detect_all()`` about 1.35x faster across the
  test corpus.  Compiled builds and PyPy keep their existing paths.
  (`Afonso Ribeiro <https://github.com/deadstrobe5>`_)

**Bug Fixes:**

- Language labels on Unicode text no longer tilt toward accent-heavy
  languages, so a French paragraph with a few accents stops coming back
  as Hungarian.  Models and input are now scored in the same
  IDF-weighted space.  Mislabels on the corpus's Unicode files fall from
  140 to 104 of 1587 (French from 20 to 4), and encodings, confidences,
  and MIME types do not move.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Null-separated ASCII records with short fields, like ``find -print0``
  output, no longer come back as UTF-16-LE at 0.95 with Chinese as the
  language.  They get the answer longer records already got: binary, or
  ASCII when the nulls are sparse.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Every answer now decodes the examined window under the name the
  caller receives.  A BOM, a BOM-less UTF-16/32 null pattern, an ISO-2022
  or HZ escape designation, or a ``<meta charset>``/``<?xml encoding>``
  declaration was trusted without decoding the rest of the window, so a
  confident answer could raise further in.  Each now has to decode the
  whole window, and the 5.x/6.x display names ``EUC-JP``, ``SHIFT_JIS``,
  ``Big5``, and ``ISO-2022-JP`` are used only when those narrower codecs
  decode it too.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude;
  `Samina <https://github.com/Samin061>`_,
  `#394 <https://github.com/chardet/chardet/pull/394>`_,
  `#396 <https://github.com/chardet/chardet/pull/396>`_)
- A ``charset=`` inside another attribute, like a refresh URL, no longer
  beats a real ``<meta charset>``, and a declaration naming an unknown
  encoding no longer hides a later one that works.  A repeated attribute
  now keeps its first value, and a ``<meta`` tag that never closes is
  ignored.
  (`Sash <https://github.com/SashaMIT>`_,
  `#389 <https://github.com/chardet/chardet/pull/389>`_)
- The ``charset`` parameter of a ``content`` attribute may now be quoted
  or have spaces around its ``=``.
  (`Huanyi Xie <https://github.com/xiehuanyi>`_,
  `#398 <https://github.com/chardet/chardet/pull/398>`_)
- Markup declarations are read the way the WHATWG prescan reads them.
  Declarations inside ``<!-- -->`` comments are ignored, ``x-user-defined``
  means Windows-1252, and a UTF-16 or UTF-32 label in ASCII markup means
  UTF-8, so an ASCII page declaring ``utf-16le`` no longer comes back as
  UTF-16-LE at 0.95.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- PEP 263 cookies are resolved the way ``tokenize.detect_encoding``
  resolves them, so ``iso-latin-1`` and similar spellings now work,
  ``utf-8-sig`` means UTF-8, and a long first line no longer hides a
  cookie on line 2.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- A PEP 263 cookie on line 2 counts only when line 1 is blank or a
  comment, as in Python, so a ``coding=`` comment after a line of code
  is ignored.
  (`Huanyi Xie <https://github.com/xiehuanyi>`_,
  `#391 <https://github.com/chardet/chardet/pull/391>`_)
- An EBCDIC ``<?xml encoding="...">`` declaration now reports
  ``text/xml`` instead of ``text/html``, which fixes the MIME type for
  ten EBCDIC RSS feeds in the test corpus.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- ``detect_all(prefer_superset=True)`` no longer lists the same name
  twice.  Greek text came back as ``Windows-1253`` at two confidences;
  each name now appears once, at its higher confidence.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- ``prefer_superset=True`` no longer swaps in a Windows code page that
  cannot decode the data, like Windows-1252 for ISO-8859-1 text holding
  0x81.  ``apply_preferred_superset`` takes an optional ``data``
  argument for the check.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- ``prefer_superset=True`` now respects ``include_encodings`` and
  ``exclude_encodings``, keeping the detected name when the filters rule
  out its superset.
  (`00200200 <https://github.com/00200200>`_,
  `#393 <https://github.com/chardet/chardet/pull/393>`_)
- ``chardetect`` now reads one byte past its 200 KB cap, so a multi-byte
  sequence cut at the cap is treated as truncated input instead of the
  end of the file.
  (`00200200 <https://github.com/00200200>`_,
  `#392 <https://github.com/chardet/chardet/pull/392>`_)
- ``lookup_encoding``'s cache is now capped at 1024 entries.  Charset
  names come from untrusted markup, so a stream of distinct spellings
  could grow it without limit.
  (`Samina <https://github.com/Samin061>`_,
  `#390 <https://github.com/chardet/chardet/pull/390>`_)
- ``UniversalDetector`` no longer treats a buffer filled to exactly
  ``max_bytes`` as the whole stream, which could turn a correct
  ``utf-8`` answer into a single-byte codec when a multi-byte sequence
  was cut at the boundary.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- A UTF-32 file with a BOM no longer comes back as UTF-16, or as
  ``utf-32-be`` with the BOM left in, when ``max_bytes`` ends the window
  partway through a code unit.  The default cap is a multiple of four,
  so only custom caps hit this.
  (`Aryan R. Ganjoo <https://github.com/AryanRG>`_,
  `#405 <https://github.com/chardet/chardet/pull/405>`_)
- ``detect_all()`` no longer puts a demoted niche Latin encoding back
  near the top.  The demoted entry now takes the confidence of the
  candidate it sits behind, so the ranking is ordered by confidence as
  documented.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Language detection now honors ``max_bytes`` instead of always reading
  up to 2 KB.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- The deprecated ``chardet.equivalences`` shim is reachable again after a
  bare ``import chardet``, resolves every name the old module had, and
  passes patches through to the module that owns each name, so
  ``mock.patch.object`` on it restores cleanly.  It warns when a name is
  used rather than at import, so importing it no longer fails under
  ``-W error::DeprecationWarning``.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- A mostly-ASCII Windows-1252 file with a single ``Ö`` or ``ö`` no
  longer detects as HP-Roman8.  The niche Latin demotion now compares
  the candidate and its replacement on the bytes they read differently,
  so one Welsh ``ŵ`` still keeps ISO-8859-14 and a Kven ``đ`` in Finnish
  still keeps ISO-8859-10.  Some corpus files that came back as
  ISO-8859-1 now come back as Windows-1252, an accepted superset.
  (`António Afonso <https://github.com/aadsm>`_ via Claude,
  `#383 <https://github.com/chardet/chardet/pull/383>`_)
- An English file whose only non-ASCII letter is a capital ``É``,
  ``À``, or ``Ó`` no longer detects as MacRoman, which reads those
  bytes as the ellipsis and curly quotes.  The era-prevalence prior now
  compares the two readings on the bytes they disagree on instead of
  standing down.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#383 <https://github.com/chardet/chardet/pull/383>`_)

**Deprecations:**

- ``EncodingInfo.is_multibyte`` is now ``is_multibyte_cjk``, since the
  flag marks CJK byte structure rather than width and is off for UTF-8,
  UTF-16 and UTF-32.  The old attribute still works with a
  ``DeprecationWarning`` and will be removed in 8.0.  ``EncodingInfo``
  is internal and never reaches ``detect()`` callers.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

**Documentation:**

- The supported encodings table no longer lists UTF-8, UTF-16, UTF-32
  and UTF-7 as single-byte.  The multi-byte column used to copy the
  registry flag that marks CJK byte structure for the structural stage,
  which is off for the Unicode encodings on purpose.  The generator now
  asks each codec whether any character takes more than one byte.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude;
  reported by `Martin Leduc <https://github.com/DecimalTurn>`_,
  `#406 <https://github.com/chardet/chardet/issues/406>`_)

**Build:**

- ``pipeline/markup.py`` is now compiled by mypyc (15 modules), so the
  markup superset promotion that moved there no longer runs interpreted
  in compiled wheels.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Test coverage is back to 100%, and CI now enforces it.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- The ``models.bin``, ``rowmax.bin``, ``idf.bin``, and ``langnorm.bin``
  formats now have one owner, ``chardet.models._format``, shared by the
  trainer and the runtime loader.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- ``scripts/verify_no_overlap.py --require-provenance`` fails unless the
  training metadata records an exclusion set matching the current test
  data.  The shipped models record none until the next full retrain.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

7.6.0 (2026-08-14)
-------------------

**Performance:**

- Compiled wheels now score bigram profiles through a small Cython
  kernel alongside mypyc, and the pair is 4.7x faster than the pure
  wheel on CPython 3.14.  ``_kernel.py`` stays plain Python (PyPy and
  pure wheels run it interpreted, unchanged), ``_kernel.pxd`` adds C
  types at build time and ships nothing, and detection output is
  bit-identical.  The kernel declares itself safe without the GIL, so
  free-threaded CPython scales instead of silently re-enabling the GIL
  on import: 3.14t runs the whole suite in ~340ms across 8 threads,
  the fastest configuration measured.  Compiled builds now need both
  hooks::

      HATCH_BUILD_HOOK_ENABLE_MYPYC=true HATCH_BUILD_HOOK_ENABLE_CUSTOM=true uv build

  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Added support for CPython 3.15, including the free-threaded build.
  No code changes were needed.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

**Bug Fixes:**

- Fixed delimited ASCII data like ``|NAME,+LAY|`` misdetecting as
  UTF-7, a follow-up to `#371
  <https://github.com/chardet/chardet/issues/371>`_.  Two new checks:
  the whole buffer must actually decode as UTF-7 (``+|`` is an illegal
  shift, so tabular data fails immediately), and a block encoding a
  single code unit must land in a script range where a lone shifted
  character plausibly occurs.  ``+LAY`` decodes to U+2C06, Glagolitic;
  no genuine lone block in the corpus lands anywhere like it, while em
  dashes, ellipses, kanji, and accented letters all pass.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Signed UTF-7 no longer reads as ASCII.  The BOM stage recognizes the
  four UTF-7 signature prefixes (``+/v8-`` and friends) when the rest
  of the buffer decodes as UTF-7 --- the prefix alone is ordinary ASCII
  (a diff of V8 source paths starts with ``+/v8``).  This is a
  deliberate divergence from WHATWG's browser-security exclusion of
  UTF-7: chardet already detects the unsigned form, so refusing only
  the signed one made no sense.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- ``detect()`` no longer returns an encoding that cannot decode the
  input it was given
  (`#380 <https://github.com/chardet/chardet/issues/380>`_).  When the
  whole input has been examined and the winner's only multi-byte
  evidence is an incomplete trailing sequence, the best candidate that
  decodes the input completely wins instead.  Genuinely truncated data
  keeps its answer: CJK cut mid-character, or input sliced at
  ``max_bytes``.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Short apostrophe-heavy English is no longer labeled Scottish Gaelic
  or Breton.  A rare-language label on an input under 128 bytes now
  needs a 0.03 lead over the best mainstream language, mirroring the
  encoding-side arbitration in ADR-0005.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Hungarian text no longer loses to a Czech reading: confusion
  rescoring compares tied pairs only under language models both
  encodings have.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Space-padded text no longer matches a degenerate Serbian model at
  high confidence.  Statistical scoring now skips repeated-whitespace
  bigrams, matching the whitespace collapse training already applies.
  Fixed 21 files plus a long-standing GB2312 known failure.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- EBCDIC text is no longer invisible to the early pipeline.  The
  binary stage treats EBCDIC's 0x05/0x15 tab and newline as whitespace
  when the data is high-byte-dominated, and the markup stage reads
  charset declarations through a cp037 decode of the head.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Fixed the last two EBCDIC sibling misdetections: a letter reading
  beating punctuation is no longer evidence by itself, and
  low-confidence near-ties scan deeper but need the category vote and
  the bigram rescore to agree.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Fixed training normalization gaps that starved ISO-8859-16 (legacy
  cedilla forms) and the 26 pre-euro encodings (the euro sign) at
  exactly the bytes that discriminate them from their siblings.
  Cedilla folds to comma-below and the euro to the currency sign
  wherever the target encoding cannot represent them.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

**Improvements:**

- Retrained every bigram model on a refreshed, deduplicated corpus
  with the ADR-0004 hardening: whitespace collapses after encoding,
  retention guards hard-fail mostly unencodable corpora, Serbian gets
  real Latin-script text, CP1006 gains its sixteen missing Urdu
  letters, and wiki markup is stripped before bigram counting.
  Training provenance is now recorded per model, so test data added
  after a retrain is detectable as such.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- New ANSI-art model.  cp437 detection now includes a profile trained
  on 16,621 text-mode art files from `16colo.rs <https://16colo.rs/>`_,
  keyed under the ``zxx`` pseudo-language and reported with
  ``language=None``.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Rare-language arbitration: a low-confidence statistical winner from a
  language with no documented legacy-encoding population (Scottish
  Gaelic, Welsh, Irish, Breton) yields to a near-tied mainstream
  candidate.  Genuine Celtic text wins by landslides and is unaffected;
  eight boundary sentinels in the test suite guard the gate.  Design
  and evidence in ADR-0005.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Confusion-group resolution is context-aware: votes are counted per
  occurrence, letter readings with no word shape are demoted, and
  art-model wins are exempt.  Fixed twelve EBCDIC and Latin files that
  were riding single-byte coin flips.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Statistical dead heats no longer resolve by candidate enumeration
  order.  Three tiebreaks: prefer the Windows superset, prefer the more
  prevalent era when there is no high-byte evidence, and prefer a
  classic-Mac candidate when line endings are bare ``\r``.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Training pipeline hardening after a cache-loss post-mortem: retrains
  that would silently drop a model now abort loudly, caches filter in
  place instead of being deleted wholesale, and the artpack fetcher
  builds into a temporary directory.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

7.5.1 (2026-08-06)
-------------------

**Bug Fixes:**

- Fixed markup-declared encodings being reported under a name that can't
  decode the input.  A page declaring ``Shift_JIS`` but using CP932
  extension characters (like ①) came back as ``SHIFT_JIS``, which fails
  ``.decode()`` on those same bytes.  Superset promotion (``CP932``,
  ``CP949``) now always fires when the reported name can't decode the
  data but the superset can.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Fixed a lying charset declaration beating genuine UTF-8 content.  A
  UTF-8 page declaring ``<meta charset="iso-8859-1">`` came back as
  ISO-8859-1, which decodes to mojibake.  Valid multi-byte UTF-8 now
  wins over a conflicting declaration; pure ASCII and real single-byte
  content still honor it.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Fixed BOM-less UTF-16 byte-order detection for pure-CJK text.  With no
  ASCII in the sample, the only null bytes come from the low byte of
  characters like U+4E00 (一), which sit in the wrong parity position, so
  short Chinese UTF-16 samples came back with reversed endianness at full
  confidence.  Byte order is now chosen by decoding both ways and
  comparing text quality, with the null signal breaking near-ties.  Found
  by scoring chardet against charset-normalizer's char-dataset.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

7.5.0 (2026-08-05)
-------------------

**Bug Fixes:**

- Fixed multi-byte encodings being eliminated when the input ends in an
  incomplete character.  Byte-validity filtering decoded with a one-shot
  strict decode, which cannot tell a truncated tail from corrupt data, so a
  single dangling lead byte dropped every CJK candidate and the result came
  down to input-length parity — a 184-byte GBK sample detected as
  ``GB18030``, the same sample minus one byte as ``Windows-1256``.  This was
  also reachable on complete, well-formed files, because chardet slices its
  own input at ``max_bytes`` and at ``_SCAN_LIMIT`` in
  ``_validate_bytes()``: a valid 14 kB GBK page with an honest
  ``<meta charset="gbk">`` lost its declaration, and with it ``text/html``
  and 0.95 confidence, whenever byte 4096 happened to split a character.
  Validity checks now decode incrementally with ``final=False``, deferring a
  partial trailing character while still rejecting corruption anywhere
  before it.
  (`António Afonso <https://github.com/aadsm>`_ via Claude,
  `#376 <https://github.com/chardet/chardet/pull/376>`_)

- Fixed ``compat_names`` (the default) leaking internal Python codec names
  for seven encodings.  ``detect()`` now returns ``ISO-8859-2``,
  ``ISO-8859-6``, ``ISO-8859-13``, ``Windows-1250``, ``Windows-1256``,
  ``Windows-1257``, and ``CP874`` instead of their lowercase codec
  spellings.  These were absent from ``_COMPAT_NAMES`` after the 7.1.0
  switch to codec-name canonicals, which made default output inconsistent
  with their siblings (e.g. ``cp1250`` vs ``Windows-1251``) and with the
  encoding-name table in :doc:`usage`.
  (`António Afonso <https://github.com/aadsm>`_ via Claude,
  `#374 <https://github.com/chardet/chardet/pull/374>`_)
- Fixed ``compat_names`` (the default) leaking the internal ``cp932`` codec
  name.  ``detect()`` now returns ``CP932`` instead of ``cp932``, matching
  its Japanese siblings (``shift_jis_2004`` → ``SHIFT_JIS``) and the value
  chardet 5.x/6.x returned.
  (`uttam12331 <https://github.com/uttam12331>`_,
  `#375 <https://github.com/chardet/chardet/pull/375>`_)

**Performance:**

- Statistical scoring now skips single-byte models that provably can't
  beat the current runner-up, using per-model row-maximum tables
  (``rowmax.bin``).  Results are bit-identical: multi-byte models are
  always scored in full and ``detect_all()`` bypasses pruning.  Mean
  detection time dropped ~2.9x with mypyc, with the largest gains on
  legacy CJK (p99 from 9.5ms to 3.3ms).
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Model tables are now ``bytes`` (native array indexing under mypyc,
  instead of boxed ``memoryview`` calls), and the model blob is
  decompressed in chunks rather than one shot: peak process memory
  dropped from 53.9 to 27.4 MiB.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Confusion-group resolution and post-processing now use
  ``bytes.translate`` prefilters instead of per-byte Python scans,
  making near-tie resolution cheaper on large inputs.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

**Improvements:**

- ``prefer_superset=True`` is now documented as the recommended mode and
  **will become the default in chardet 8.0**.  Detection examines at most
  ``max_bytes`` of input, so only the superset encoding is guaranteed to
  decode bytes beyond that window — the same reasoning behind the
  WHATWG/W3C Encoding Standard's rule that browsers decode ``ascii`` and
  ``iso-8859-1`` content as ``windows-1252``.  Callers that depend on
  subset names should start passing ``prefer_superset=False`` explicitly.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- ``chardet.equivalences`` is now a deprecation shim.  Accuracy-evaluation
  predicates (``is_correct``, ``is_equivalent_detection``, etc.) moved to
  ``chardet.evaluation``; public-API encoding-name remapping
  (``apply_compat_names``, ``apply_preferred_superset``) moved to
  ``chardet.output_names``.  Existing imports keep working with a
  ``DeprecationWarning``.  ``chardet.equivalences`` will be removed in 8.0.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Internal pipeline reorganization: language detection,
  markup-superset promotion, and post-processing rank corrections moved
  out of the orchestrator into ``pipeline/language.py``,
  ``pipeline/markup.py``, and ``pipeline/postprocess.py`` respectively.
  No behavior change.  The two new modules are also added to the mypyc
  compilation list.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

7.4.3 (2026-04-13)
-------------------

**Bug Fixes:**

- Fixed ``ValueError: embedded null character`` crash when input contained
  a ``<meta charset>`` declaration with a null byte in the encoding name
  (e.g. ``b'<meta charset="\x00utf-8">'``). ``codecs.lookup()`` raises
  ``ValueError`` on embedded nulls, and ``lookup_encoding()`` was only
  catching ``LookupError``. Also added defensive ``ValueError`` catches
  in ``_validate_bytes()`` and ``_to_utf8()`` for completeness.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#369 <https://github.com/chardet/chardet/issues/369>`_)

7.4.2 (2026-04-12)
-------------------

**Bug Fixes:**

- Fixed ``RuntimeError: pipeline must always return at least one result``
  on ~2% of all possible two-byte inputs (e.g. ``b"\xf9\x92"``).
  Multi-byte encodings like CP932 and Johab could score above the
  structural confidence threshold on very short inputs, but then
  statistical scoring would return nothing, leaving the pipeline with an
  empty result list instead of falling through to the ``no_match_encoding``
  fallback.
  (`Jason Barnett <https://github.com/jasonwbarnett>`_ via Claude,
  `#367 <https://github.com/chardet/chardet/issues/367>`_,
  `#368 <https://github.com/chardet/chardet/pull/368>`_)

**Improvements:**

- Added ~90 encoding aliases from the WHATWG Encoding Standard and IANA
  Character Sets registry so that ``<meta charset>`` labels like
  ``x-cp1252``, ``x-sjis``, ``dos-874``, ``csUTF8``, and the
  ``cswindows*`` family all resolve correctly through the markup detection
  stage. Every alias was driven by a failing spec-compliance test.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#366 <https://github.com/chardet/chardet/pull/366>`_)
- Added a spec-compliance test suite covering Python decode round-trips
  for all 86 registry encodings, WHATWG web-platform label resolution,
  IANA preferred MIME names, and Unicode/RFC conformance (BOM sniffing,
  UTF-8 boundary cases, UTF-16 surrogate pairs). This is the test suite
  that would have caught the 7.4.1 BOM bug before release.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#366 <https://github.com/chardet/chardet/pull/366>`_)

7.4.1 (2026-04-07)
-------------------

**Bug Fixes:**

- BOM-prefixed UTF-16 and UTF-32 input now reports ``utf-16`` and
  ``utf-32`` instead of the endian-specific variants. Python's
  ``utf-16-le``/``utf-16-be``/``utf-32-le``/``utf-32-be`` codecs keep
  the BOM as a U+FEFF in the decoded string, while ``utf-16``/``utf-32``
  strip it, so callers passing the detection result directly to
  ``.decode()`` were getting a stray BOM at the start of their text.
  BOM-less UTF-16/32 detection (via null-byte patterns) is unchanged
  and still returns the endian-specific name.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#364 <https://github.com/chardet/chardet/issues/364>`_,
  `#365 <https://github.com/chardet/chardet/pull/365>`_)

7.4.0 (2026-03-26)
-------------------

**Performance:**

- Switched to dense zlib-compressed model format (v2): models are now
  stored as contiguous ``memoryview`` slices of a single decompressed
  blob, eliminating per-model ``struct.unpack`` overhead. Cold start
  (import + first detect) dropped from ~75ms to ~13ms with mypyc.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#354 <https://github.com/chardet/chardet/pull/354>`_)

**Accuracy:**

- Accuracy improved from 98.6% to 99.3% (2499/2517 files) through
  a combination of training and scoring improvements:

  - Eliminated train/test data overlap by content-fingerprinting test
    suite articles and excluding them from training data
    (`#351 <https://github.com/chardet/chardet/pull/351>`_)
  - Added MADLAD-400 and Wikipedia as supplemental training sources to
    fill gaps left by exclusion filtering
    (`#351 <https://github.com/chardet/chardet/pull/351>`_)
  - Improved non-ASCII bigram scoring: high-byte bigrams are now
    preserved during training (instead of being crushed by global
    normalization), and weighted by per-bigram IDF so encoding-specific
    byte patterns contribute proportionally to how discriminative they
    are (`#352 <https://github.com/chardet/chardet/pull/352>`_)
  - Added encoding-aware substitution filtering: character substitutions
    during training now only apply for characters the target encoding
    cannot represent
  - Increased training samples from 15K to 25K per language/encoding pair
    (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

**Bug Fixes:**

- Added dedicated structural analyzers for CP932, CP949, and
  Big5-HKSCS: these superset encodings previously shared their base
  encoding's byte-range analyzer, missing extended ranges unique to each
  superset
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#353 <https://github.com/chardet/chardet/pull/353>`_)

7.3.0 (2026-03-24)
-------------------

**License:**

- **0BSD license** — the project license has been changed from MIT to
  `0BSD <https://opensource.org/license/0bsd>`_, a maximally permissive
  license with no attribution requirement. All prior 7.x releases
  should also be considered 0BSD licensed as of this release.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

**Features:**

- Added ``mime_type`` field to detection results — identifies file types
  for both binary (via magic number matching) and text content. Returned
  in all ``detect()``, ``detect_all()``, and ``UniversalDetector`` results.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#350 <https://github.com/chardet/chardet/pull/350>`_)
- New ``pipeline/magic.py`` module detects 40+ binary file formats
  including images, audio/video, archives, documents, executables, and
  fonts. ZIP-based formats (XLSX, DOCX, JAR, APK, EPUB, wheel,
  OpenDocument) are distinguished by entry filenames.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#350 <https://github.com/chardet/chardet/pull/350>`_)

**Bug Fixes:**

- Fixed incorrect equivalence between UTF-16-LE and UTF-16-BE in
  accuracy testing — these are distinct encodings with different byte
  order, not interchangeable
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

**Performance:**

- Added 4 new modules to mypyc compilation (orchestrator, confusion,
  magic, ascii), bringing the total to 11 compiled modules
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Capped statistical scoring at 16 KB — bigram models converge quickly,
  so large files no longer score the full 200 KB. Worst-case detection
  time dropped from 62ms to 26ms with no accuracy loss.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Replaced ``dataclasses.replace()`` with direct ``DetectionResult``
  construction on hot paths, eliminating ~354k function calls per full
  test suite run
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

**Build:**

- Added riscv64 to the mypyc wheel build matrix — prebuilt wheels are
  now published for RISC-V Linux alongside existing architectures
  (`Bruno Verachten <https://github.com/gounthar>`_,
  `#348 <https://github.com/chardet/chardet/pull/348>`_)

7.2.0 (2026-03-17)
-------------------

**Features:**

- Added ``include_encodings`` and ``exclude_encodings`` parameters to
  :func:`~chardet.detect`, :func:`~chardet.detect_all`, and
  :class:`~chardet.UniversalDetector` — restrict or exclude specific
  encodings from the candidate set, with corresponding
  ``-i``/``--include-encodings`` and ``-x``/``--exclude-encodings``
  CLI flags
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#343 <https://github.com/chardet/chardet/pull/343>`_)
- Added ``no_match_encoding`` (default ``"cp1252"``) and
  ``empty_input_encoding`` (default ``"utf-8"``) parameters — control
  which encoding is returned when no candidate survives the pipeline or
  the input is empty, with corresponding CLI flags
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#343 <https://github.com/chardet/chardet/pull/343>`_)
- Added ``-l``/``--language`` flag to ``chardetect`` CLI — shows the
  detected language (ISO 639-1 code and English name) alongside the encoding
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#342 <https://github.com/chardet/chardet/pull/342>`_)

7.1.0 (2026-03-11)
-------------------

**Features:**

- Added PEP 263 encoding declaration detection — ``# -*- coding: ... -*-``
  and ``# coding=...`` declarations on lines 1–2 of Python source files are
  now recognized with confidence 0.95
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#249 <https://github.com/chardet/chardet/issues/249>`_)
- Added ``chardet.universaldetector`` backward-compatibility stub so that
  ``from chardet.universaldetector import UniversalDetector`` works with a
  deprecation warning
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#341 <https://github.com/chardet/chardet/issues/341>`_)

**Fixes:**

- Fixed false UTF-7 detection of ASCII text containing ``++`` or ``+word``
  patterns
  (`Dan Blanchard <https://github.com/dan-blanchard>`_,
  `#332 <https://github.com/chardet/chardet/issues/332>`_,
  `#335 <https://github.com/chardet/chardet/pull/335>`_)
- Fixed 0.5s startup cost on first ``detect()`` call — model norms are now
  computed during loading instead of lazily iterating 21M entries
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#333 <https://github.com/chardet/chardet/issues/333>`_,
  `#336 <https://github.com/chardet/chardet/pull/336>`_)
- Fixed undocumented encoding name changes between chardet 5.x and 7.0 —
  ``detect()`` now returns chardet 5.x-compatible names by default
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
  `#338 <https://github.com/chardet/chardet/pull/338>`_)
- Improved ISO-2022-JP family detection — recognizes ESC sequences for
  ISO-2022-JP-2004 (JIS X 0213) and ISO-2022-JP-EXT (JIS X 0201 Kana)
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Fixed silent truncation of corrupt model data (``iter_unpack`` yielded
  fewer tuples instead of raising)
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Fixed incorrect date in LICENSE
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)

**Performance:**

- 5.5x faster first-detect time (~0.42s → ~0.075s) by computing model
  norms as a side-product of ``load_models()``
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- ~40% faster model parsing via ``struct.iter_unpack`` for bulk entry
  extraction (eliminates ~305K individual ``unpack`` calls)
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

**New API parameters:**

- Added ``compat_names`` parameter (default ``True``) to
  :func:`~chardet.detect`, :func:`~chardet.detect_all`, and
  :class:`~chardet.UniversalDetector` — set to ``False`` to get raw Python
  codec names instead of chardet 5.x/6.x compatible display names
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Added ``prefer_superset`` parameter (default ``False``) — remaps legacy
  ISO/subset encodings to their modern Windows/CP superset equivalents
  (e.g., ASCII → Windows-1252, ISO-8859-1 → Windows-1252).
  **This will default to ``True`` in the next major version (8.0).**
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Deprecated ``should_rename_legacy`` in favor of ``prefer_superset`` —
  a deprecation warning is emitted when used
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

**Improvements:**

- Switched internal canonical encoding names to Python codec names
  (e.g., ``"utf-8"`` instead of ``"UTF-8"``), with ``compat_names``
  controlling the public output format.  See :doc:`usage` for the full
  mapping table.
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Added ``lookup_encoding()`` to ``registry`` for case-insensitive
  resolution of arbitrary encoding name input to canonical names
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Achieved 100% line coverage across all source modules (+31 tests)
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Updated benchmark numbers: 98.2% encoding accuracy, 95.2% language
  accuracy on 2,510 test files
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Pinned test-data cloning to chardet release version tags for
  reproducible builds
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

7.0.1 (2026-03-04)
-------------------

**Fixes:**

- Fixed false UTF-7 detection of SHA-1 git hashes
  (`Alex Rembish <https://github.com/rembish>`_,
  `#324 <https://github.com/chardet/chardet/pull/324>`_)
- Fixed ``_SINGLE_LANG_MAP`` missing aliases for single-language encoding
  lookup (e.g., ``big5`` → ``big5hkscs``)
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- Fixed PyPy ``TypeError`` in UTF-7 codec handling
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)

**Improvements:**

- Retrained bigram models — 24 previously failing test cases now pass
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- Updated language equivalences for mutual intelligibility (Slovak/Czech,
  East Slavic + Bulgarian, Malay/Indonesian, Scandinavian languages)
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)

7.0.0 (2026-03-02)
-------------------

Ground-up, 0BSD-licensed rewrite of chardet
(`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude,
`#322 <https://github.com/chardet/chardet/pull/322>`_). Same package name,
same public API — drop-in replacement for chardet 5.x/6.x.

**Highlights:**

- **0BSD license** (previous versions were LGPL)
- **96.8% accuracy** on 2,179 test files (+2.3pp vs chardet 6.0.0,
  +7.7pp vs charset-normalizer)
- **41x faster** than chardet 6.0.0 with mypyc (**28x** pure Python),
  **7.5x faster** than charset-normalizer
- **Language detection** for every result (90.5% accuracy across 49
  languages)
- **99 encodings** across six eras (MODERN_WEB, LEGACY_ISO, LEGACY_MAC,
  LEGACY_REGIONAL, DOS, MAINFRAME)
- **12-stage detection pipeline** — BOM, UTF-16/32 patterns, escape
  sequences, binary detection, markup charset, ASCII, UTF-8 validation,
  byte validity, CJK gating, structural probing, statistical scoring,
  post-processing; the markup stage's PEP 263 declaration sniffing was
  requested by `patrikha <https://github.com/patrikha>`_ in
  `#249 <https://github.com/chardet/chardet/issues/249>`_
- **Bigram frequency models** trained on CulturaX multilingual corpus
  data for all supported language/encoding pairs
- **Optional mypyc compilation** — 1.49x additional speedup on CPython
- **Thread-safe** ``detect()`` and ``detect_all()`` with no measurable
  overhead; scales on free-threaded Python 3.13t+
- **Negligible import memory** (96 B)
- **Zero runtime dependencies**

**Breaking changes vs 6.0.0:**

- ``detect()`` and ``detect_all()`` now default to
  ``encoding_era=EncodingEra.ALL`` (6.0.0 defaulted to ``MODERN_WEB``)
- Internal architecture is completely different (probers replaced by
  pipeline stages). Only the public API is preserved.
- ``LanguageFilter`` is accepted but ignored (deprecation warning
  emitted)
- ``chunk_size`` is accepted but ignored (deprecation warning emitted)

6.0.0.post1 (2026-02-22)
-------------------------

- Fixed ``__version__`` not being set correctly in the package
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)

6.0.0 (2026-02-22)
-------------------

**Features:**

- Unified single-byte charset detection with proper language-specific
  bigram models for all single-byte encodings (replaces ``Latin1Prober``
  and ``MacRomanProber`` heuristics)
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- 38 new languages: Arabic, Belarusian, Breton, Croatian, Czech, Danish,
  Dutch, English, Esperanto, Estonian, Farsi, Finnish, French, German,
  Icelandic, Indonesian, Irish, Italian, Kazakh, Latvian, Lithuanian,
  Macedonian, Malay, Maltese, Norwegian, Polish, Portuguese, Romanian,
  Scottish Gaelic, Serbian, Slovak, Slovene, Spanish, Swedish, Tajik,
  Ukrainian, Vietnamese, Welsh
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- ``EncodingEra`` filtering via new ``encoding_era`` parameter
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- ``max_bytes`` and ``chunk_size`` parameters for ``detect()``,
  ``detect_all()``, and ``UniversalDetector``; chunked processing was
  proposed by `deedy5 <https://github.com/deedy5>`_ in
  `#284 <https://github.com/chardet/chardet/issues/284>`_
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- ``-e``/``--encoding-era`` CLI flag
  (`Dan Blanchard <https://github.com/dan-blanchard>`_ via Claude)
- EBCDIC detection (CP037, CP500)
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- Direct GB18030 support (replaces redundant GB2312 prober)
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- Binary file detection
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- Python 3.12, 3.13, and 3.14 support
  (`Hugo van Kemenade <https://github.com/hugovk>`_,
  `#283 <https://github.com/chardet/chardet/pull/283>`_)
- GitHub Codespaces support
  (`oxygen dioxide <https://github.com/oxygen-dioxide>`_,
  `#312 <https://github.com/chardet/chardet/pull/312>`_)

**Breaking changes:**

- Dropped Python 3.7, 3.8, and 3.9 (requires Python 3.10+)
- Removed ``Latin1Prober`` and ``MacRomanProber``
- Removed EUC-TW support
- Removed ``LanguageFilter.NONE``
- ``detect()`` default changed to ``encoding_era=EncodingEra.MODERN_WEB``

**Fixes:**

- Fixed CP949 state machine
  (`nenw* <https://github.com/HelloWorld017>`_,
  `#268 <https://github.com/chardet/chardet/pull/268>`_)
- Fixed SJIS distribution analysis (second-byte range >= 0x80)
  (`Kadir Can Ozden <https://github.com/bysiber>`_,
  `#315 <https://github.com/chardet/chardet/pull/315>`_)
- Fixed ``max_bytes`` not being passed to ``UniversalDetector``
  (`Kadir Can Ozden <https://github.com/bysiber>`_,
  `#314 <https://github.com/chardet/chardet/pull/314>`_)
- Fixed UTF-16/32 detection for non-ASCII-heavy text
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- Fixed GB18030 ``char_len_table``
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- Fixed UTF-8 state machine
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- Fixed ``detect_all()`` returning inactive probers
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- Fixed early cutoff bug
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- Updated LGPLv2.1 license text for remote-only FSF address
  (`Ben Beasley <https://github.com/musicinmybrain>`_,
  `#307 <https://github.com/chardet/chardet/pull/307>`_)

5.2.0 (2023-08-01)
-------------------

- Added support for running the CLI via ``python -m chardet``
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)

5.1.0 (2022-12-01)
-------------------

- Added ``should_rename_legacy`` argument to remap legacy encoding names
  to modern equivalents
  (`Dan Blanchard <https://github.com/dan-blanchard>`_,
  `#264 <https://github.com/chardet/chardet/pull/264>`_)
- Added MacRoman encoding prober
  (`Elia Robyn Lake <https://github.com/rspeer>`_)
- Added ``--minimal`` flag to ``chardetect`` CLI
  (`Dan Blanchard <https://github.com/dan-blanchard>`_,
  `#214 <https://github.com/chardet/chardet/pull/214>`_)
- Added type annotations and mypy CI
  (`Jon Dufresne <https://github.com/jdufresne>`_,
  `#261 <https://github.com/chardet/chardet/pull/261>`_)
- Added support for Python 3.11
  (`Hugo van Kemenade <https://github.com/hugovk>`_,
  `#274 <https://github.com/chardet/chardet/pull/274>`_)
- Added ISO-8859-15 capital letter sharp S handling
  (`Simon Waldherr <https://github.com/SimonWaldherr>`_,
  `#222 <https://github.com/chardet/chardet/pull/222>`_)
- Clarified LGPL version in license trove classifier
  (`Ben Beasley <https://github.com/musicinmybrain>`_,
  `#255 <https://github.com/chardet/chardet/pull/255>`_)
- Removed support for Python 3.6
  (`Jon Dufresne <https://github.com/jdufresne>`_,
  `#260 <https://github.com/chardet/chardet/pull/260>`_)

5.0.0 (2022-06-25)
-------------------

- Added Johab Korean prober
  (`grizlupo <https://github.com/grizlupo>`_,
  `#172 <https://github.com/chardet/chardet/pull/172>`_,
  `#207 <https://github.com/chardet/chardet/pull/207>`_)
- Added UTF-16/32 BE/LE probers
  (`Jason Zavaglia <https://github.com/jpz>`_,
  `#109 <https://github.com/chardet/chardet/pull/109>`_,
  `#206 <https://github.com/chardet/chardet/pull/206>`_)
- Added test data for Croatian, Czech, Hungarian, Polish, Slovak,
  Slovene, Greek, Turkish
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- Improved XML tag filtering
  (`Dan Blanchard <https://github.com/dan-blanchard>`_,
  `#208 <https://github.com/chardet/chardet/pull/208>`_)
- Made ``detect_all`` return child prober confidences
  (`Dan Blanchard <https://github.com/dan-blanchard>`_,
  `#210 <https://github.com/chardet/chardet/pull/210>`_)
- Added support for Python 3.10
  (`Hugo van Kemenade <https://github.com/hugovk>`_,
  `#232 <https://github.com/chardet/chardet/pull/232>`_)
- Slight performance increase
  (`deedy5 <https://github.com/deedy5>`_,
  `#252 <https://github.com/chardet/chardet/pull/252>`_)
- Dropped Python 2.7, 3.4, 3.5 (requires Python 3.6+)

4.0.0 (2020-12-10)
-------------------

- Added ``detect_all()`` function returning all candidate encodings
  (`Damien <https://github.com/mdamien>`_,
  `#111 <https://github.com/chardet/chardet/pull/111>`_)
- Converted single-byte charset probers to nested dicts (performance)
  (`Dan Blanchard <https://github.com/dan-blanchard>`_,
  `#121 <https://github.com/chardet/chardet/pull/121>`_)
- ``CharsetGroupProber`` now short-circuits on definite matches
  (performance)
  (`Dan Blanchard <https://github.com/dan-blanchard>`_,
  `#203 <https://github.com/chardet/chardet/pull/203>`_)
- Added ``language`` field to ``detect_all`` output
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- Switched from Travis to GitHub Actions
  (`Dan Blanchard <https://github.com/dan-blanchard>`_,
  `#204 <https://github.com/chardet/chardet/pull/204>`_)
- Dropped Python 2.6, 3.4, 3.5

3.0.4 (2017-06-08)
-------------------

- Fixed packaging issue with ``pytest_runner``
  (`Zac Medico <https://github.com/zmedico>`_,
  `#119 <https://github.com/chardet/chardet/pull/119>`_)
- Included ``test.py`` in source distribution
  (`Zac Medico <https://github.com/zmedico>`_,
  `#118 <https://github.com/chardet/chardet/pull/118>`_)
- Updated old URLs in README and docs
  (`Qi Fan <https://github.com/qfan>`_,
  `#123 <https://github.com/chardet/chardet/pull/123>`_;
  `Jon Dufresne <https://github.com/jdufresne>`_,
  `#129 <https://github.com/chardet/chardet/pull/129>`_)

3.0.3 (2017-05-16)
-------------------

- Fixed crash when debug logging was enabled
  (`Dan Blanchard <https://github.com/dan-blanchard>`_,
  `#117 <https://github.com/chardet/chardet/pull/117>`_)

3.0.2 (2017-04-12)
-------------------

- Fixed ``detect`` sometimes returning ``None`` instead of a result dict
  (`Dan Blanchard <https://github.com/dan-blanchard>`_,
  `#114 <https://github.com/chardet/chardet/pull/114>`_)

3.0.1 (2017-04-11)
-------------------

- Fixed crash in EUC-TW prober with certain strings
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)

3.0.0 (2017-04-11)
-------------------

- Added Turkish ISO-8859-9 detection
  (`queeup <https://github.com/queeup>`_)
- Modernized naming conventions (``typical_positive_ratio`` instead of
  ``mTypicalPositiveRatio``)
  (`Dan Blanchard <https://github.com/dan-blanchard>`_,
  `#107 <https://github.com/chardet/chardet/pull/107>`_)
- Added ``language`` property to probers and results
  (`Dan Blanchard <https://github.com/dan-blanchard>`_,
  `#108 <https://github.com/chardet/chardet/pull/108>`_)
- Switched from Travis to GitHub Actions
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- Fixed ``CharsetGroupProber.state`` not being set to ``FOUND_IT``
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)
- Added Hypothesis-based fuzz testing
  (`David R. MacIver <https://github.com/DRMacIver>`_,
  `#66 <https://github.com/chardet/chardet/pull/66>`_)
- Don't indicate byte order for UTF-16/32 with given BOM, for
  compatibility with ``decode()``
  (`Sebastian Noack <https://github.com/snoack>`_,
  `#73 <https://github.com/chardet/chardet/pull/73>`_)
- Stop reading file immediately when file type is known
  (`Jason Zavaglia <https://github.com/jpz>`_,
  `#103 <https://github.com/chardet/chardet/pull/103>`_)

chardet 2.3.0 (2014-10-07)
--------------------------

- Added CP932 detection
  (`hashy <https://github.com/hashy>`_)
- Fixed UTF-8 BOM not detected as UTF-8-SIG
  (`atbest <https://github.com/atbest>`_,
  `#32 <https://github.com/chardet/chardet/pull/32>`_)
- Switched ``chardetect`` to use ``argparse``
  (`Dan Blanchard <https://github.com/dan-blanchard>`_)

chardet 2.2.1 (2013-12-18)
---------------------------

- Fixed missing parenthesis in ``chardetect.py``
  (`Owen <https://github.com/oparrish>`_,
  `#12 <https://github.com/chardet/chardet/pull/12>`_)

chardet 2.2.0 (2013-12-16)
---------------------------

Merged the charade fork back into chardet, unifying Python 2 and Python 3
support under the original package name.

- Added CP949 detection
  (`Kyung-hown Chung <https://github.com/puzzlet>`_)
- Fixed BOM detection
  (`Jean Boussier <https://github.com/byroot>`_)

charade 1.0.3 (2013-01-18)
---------------------------

- Fixed codecs usage for compatibility
  (`Ian Cordasco <https://github.com/sigmavirus24>`_)

charade 1.0.2 (2013-01-18)
---------------------------

- Fixed BOM detection
  (`Jean Boussier <https://github.com/byroot>`_)
- Improved multibyte sequence handling
  (`Kyung-hown Chung <https://github.com/puzzlet>`_)

charade 1.0.1 (2012-12-03)
---------------------------

- Version fix
  (`Ian Cordasco <https://github.com/sigmavirus24>`_)

charade 1.0.0 (2012-12-02)
---------------------------

- Initial release: Python 3 port of chardet, forked as a separate package
  (`Ian Cordasco <https://github.com/sigmavirus24>`_)

chardet 2.1.1 (2012-10-01)
---------------------------

- Bumped version past Mark Pilgrim's last release
- ``chardetect`` can now read from stdin
  (`Erik Rose <https://github.com/erikrose>`_)
- Fixed BOM byte strings for UCS-4-2143 and UCS-4-3412
  (`Toshio Kuratomi <https://github.com/abadger>`_)
- Restored Mark Pilgrim's original docs and COPYING file
  (`Toshio Kuratomi <https://github.com/abadger>`_)

chardet 1.1 (2012-07-27)
-------------------------

- Added ``chardetect`` CLI tool
  (`Erik Rose <https://github.com/erikrose>`_)
- Fixed ``utf8prober`` crash when character is out of range
  (`David Cramer <https://github.com/dcramer>`_)
- Cleaned up detection logic to fail gracefully
  (`David Cramer <https://github.com/dcramer>`_)
- Fixed feed encoding errors
  (`David Cramer <https://github.com/dcramer>`_)

chardet 1.0.1 (2008-04-19)
---------------------------

- Packaging fix, added egg distributions for Python 2.4 and 2.5
  (`Mark Pilgrim <https://github.com/a2mark>`_)

chardet 1.0 (2006-12-23)
-------------------------

- Initial release: Python 2 port of Mozilla's universal charset detector
  (`Mark Pilgrim <https://github.com/a2mark>`_)
