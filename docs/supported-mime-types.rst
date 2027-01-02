Supported MIME Types
====================

chardet identifies **126 MIME types** across binary and text
content. Binary files are identified by magic number signatures;
text files get MIME types from the detection pipeline stage that
identified them, or default to ``text/plain``.

.. list-table::
   :header-rows: 1
   :widths: 40 40

   * - MIME Type
     - Detection Method
   * - ``application/dicom``
     - DICM at offset 128
   * - ``application/epub+zip``
     - ZIP mimetype entry or META-INF/container.xml
   * - ``application/fits``
     - FITS header (SIMPLE and BITPIX)
   * - ``application/gzip``
     - Magic (1f 8b)
   * - ``application/java-archive``
     - ZIP entry (META-INF/MANIFEST.MF)
   * - ``application/java-vm``
     - Magic (ca fe ba be, version >= 45)
   * - ``application/octet-stream``
     - Default for unknown binary
   * - ``application/pdf``
     - Magic (25 50 44 46)
   * - ``application/tzif``
     - Magic (54 5a 69 66)
   * - ``application/vnd.android.dex``
     - Magic (64 65 78 0a)
   * - ``application/vnd.android.package-archive``
     - ZIP entry (AndroidManifest.xml)
   * - ``application/vnd.apache.arrow.file``
     - Magic (41 52 52 4f 57 31)
   * - ``application/vnd.apache.parquet``
     - Magic (50 41 52 31)
   * - ``application/vnd.debian.binary-package``
     - Magic (!<arch>, first member debian-binary)
   * - ``application/vnd.hdfgroup.hdf5``
     - Magic (89 48 44 46)
   * - ``application/vnd.iccprofile``
     - acsp at offset 36, version at offset 8
   * - ``application/vnd.microsoft.portable-executable``
     - Magic (4d 5a)
   * - ``application/vnd.ms-asf``
     - Magic (30 26 b2 75 8e 66 cf 11)
   * - ``application/vnd.ms-cab-compressed``
     - Magic (4d 53 43 46)
   * - ``application/vnd.oasis.opendocument.base``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.chart``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.chart-template``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.formula``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.formula-template``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.graphics``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.graphics-template``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.image``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.image-template``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.presentation``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.presentation-template``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.spreadsheet``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.spreadsheet-template``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.text``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.text-master``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.text-master-template``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.text-template``
     - ZIP mimetype entry
   * - ``application/vnd.oasis.opendocument.text-web``
     - ZIP mimetype entry
   * - ``application/vnd.openxmlformats-officedocument.presentationml.presentation``
     - ZIP entry (ppt/)
   * - ``application/vnd.openxmlformats-officedocument.spreadsheetml.sheet``
     - ZIP entry (xl/)
   * - ``application/vnd.openxmlformats-officedocument.wordprocessingml.document``
     - ZIP entry (word/)
   * - ``application/vnd.rar``
     - Magic (52 61 72 21)
   * - ``application/vnd.tcpdump.pcap``
     - Magic (d4 c3 b2 a1)
   * - ``application/wasm``
     - Magic (00 61 73 6d)
   * - ``application/x-7z-compressed``
     - Magic (37 7a bc af 27 1c)
   * - ``application/x-archive``
     - Magic (!<arch>)
   * - ``application/x-blender``
     - Magic (BLENDER, pointer size, byte order, version, block code)
   * - ``application/x-bplist``
     - Magic (bplist00)
   * - ``application/x-bzip2``
     - Magic (42 5a 68)
   * - ``application/x-elf``
     - Magic (7f 45 4c 46)
   * - ``application/x-gettext-translation``
     - Magic (de 12 04 95)
   * - ``application/x-gguf``
     - Magic (47 47 55 46)
   * - ``application/x-lz4``
     - Magic (04 22 4d 18)
   * - ``application/x-mach-binary``
     - Magic (fe ed fa ce/cf)
   * - ``application/x-matlab-data``
     - MATLAB header text and version at offset 124
   * - ``application/x-msaccess``
     - Magic (00 01 00 00, Standard Jet DB or Standard ACE DB)
   * - ``application/x-netcdf``
     - Magic (43 44 46 followed by 01, 02, or 05)
   * - ``application/x-nib``
     - Magic (NIBArchive)
   * - ``application/x-numpy-data``
     - Magic (93 4e 55 4d 50 59)
   * - ``application/x-ole-storage``
     - Magic (d0 cf 11 e0 a1 b1 1a e1)
   * - ``application/x-pcapng``
     - Magic (0a 0d 0d 0a, byte-order mark at offset 8)
   * - ``application/x-qt-translation``
     - Magic (3c b8 64 18 ca ef 9c 95)
   * - ``application/x-rpm``
     - Magic (ed ab ee db)
   * - ``application/x-snappy-framed``
     - Magic (ff 06 00 00 73 4e 61 50 70 59)
   * - ``application/x-sqlite3``
     - Magic (53 51 4c 69 74 65)
   * - ``application/x-tar``
     - ustar at offset 257
   * - ``application/x-wheel+zip``
     - ZIP entry (\*.dist-info/)
   * - ``application/x-xz``
     - Magic (fd 37 7a 58 5a 00)
   * - ``application/zip``
     - Magic (50 4b 03 04)
   * - ``application/zlib``
     - Magic (78 01/5e/9c/da), and the data decompresses
   * - ``application/zstd``
     - Magic (28 b5 2f fd)
   * - ``audio/aac``
     - ADTS frame headers (ff f1/f9)
   * - ``audio/ac3``
     - Frame headers (0b 77, version 8)
   * - ``audio/aiff``
     - FORM subtype (AIFF)
   * - ``audio/eac3``
     - Frame headers (0b 77, version 16)
   * - ``audio/flac``
     - Magic (66 4c 61 43)
   * - ``audio/midi``
     - Magic (4d 54 68 64)
   * - ``audio/mp4``
     - ftyp brand (M4A)
   * - ``audio/mpeg``
     - Magic (49 44 33)
   * - ``audio/ogg``
     - Magic (4f 67 67 53)
   * - ``audio/wav``
     - RIFF subtype (WAVE)
   * - ``font/collection``
     - Magic (74 74 63 66)
   * - ``font/otf``
     - Magic (4f 54 54 4f)
   * - ``font/ttf``
     - Magic (00 01 00 00)
   * - ``font/woff``
     - Magic (77 4f 46 46)
   * - ``font/woff2``
     - Magic (77 4f 46 32)
   * - ``image/avif``
     - ftyp brand (avif)
   * - ``image/bmp``
     - Magic (42 4d, known DIB header size)
   * - ``image/gif``
     - Magic (GIF89a)
   * - ``image/heic``
     - ftyp brand (heic)
   * - ``image/heic-sequence``
     - ftyp brand (hevc)
   * - ``image/heif``
     - ftyp brand (mif1)
   * - ``image/heif-sequence``
     - ftyp brand (msf1)
   * - ``image/jp2``
     - JPEG 2000 signature box
   * - ``image/jpeg``
     - Magic (ff d8 ff)
   * - ``image/jpm``
     - JPEG 2000 ftyp brand (jpm)
   * - ``image/jpx``
     - JPEG 2000 ftyp brand (jpx)
   * - ``image/jxl``
     - Magic (00 00 00 0c 4a 58 4c 20)
   * - ``image/ktx``
     - Magic (ab 4b 54 58 20 31 31 bb 0d 0a 1a 0a)
   * - ``image/ktx2``
     - Magic (ab 4b 54 58 20 32 30 bb 0d 0a 1a 0a)
   * - ``image/png``
     - Magic (89 50 4e 47)
   * - ``image/qoi``
     - Magic (71 6f 69 66)
   * - ``image/tiff``
     - Magic (4d 4d 00 2a)
   * - ``image/vnd.adobe.photoshop``
     - Magic (38 42 50 53)
   * - ``image/vnd.djvu``
     - AT&TFORM subtype (DJVU, DJVM, DJVI)
   * - ``image/vnd.microsoft.icon``
     - Magic (00 00 01 00)
   * - ``image/vnd.ms-dds``
     - Magic (44 44 53 20 7c 00 00 00)
   * - ``image/webp``
     - RIFF subtype (WEBP)
   * - ``image/x-canon-cr3``
     - ftyp brand (crx)
   * - ``image/x-exr``
     - Magic (76 2f 31 01 02)
   * - ``image/x-icns``
     - Magic (69 63 6e 73)
   * - ``model/gltf-binary``
     - Magic (67 6c 54 46)
   * - ``text/css``
     - Markup charset (CSS ``@charset`` rule)
   * - ``text/html``
     - Markup charset (HTML meta tags)
   * - ``text/plain``
     - Default for text encodings
   * - ``text/x-python``
     - Markup charset (PEP 263 declaration)
   * - ``text/xml``
     - Markup charset (XML declaration)
   * - ``video/3gpp``
     - ftyp brand (3gp4 through 3gp9)
   * - ``video/3gpp2``
     - ftyp brand (3g2a through 3g2c)
   * - ``video/mj2``
     - JPEG 2000 ftyp brand (mjp2)
   * - ``video/mp4``
     - ftyp brand (isom)
   * - ``video/ogg``
     - Ogg stream header (Theora)
   * - ``video/quicktime``
     - ftyp brand (qt)
   * - ``video/webm``
     - Magic (1a 45 df a3)
   * - ``video/x-flv``
     - Magic (46 4c 56 01)
   * - ``video/x-matroska``
     - EBML DocType (matroska)
   * - ``video/x-msvideo``
     - RIFF subtype (AVI)
