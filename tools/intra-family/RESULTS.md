# Can X3 afford native Latin italics alongside a full Traditional Chinese family?

**Host result.** Yes at a simulated 32 free MMU pages. An upright Chinese pair plus two Western subsets took 26 pages. The complete four-file family needed 40. The goal of the next test is to confirm the actual mapping budget, heap headroom and pagination on X3. No hardware results are claimed.

## Family admission

GenKiMinEBGaramondTW Original, excluding Medium. A uses the existing synthetic slant. B has full native italic files with upright Chinese outlines. C retains B's printable ASCII, Latin letters and combining diacritics with OpenType closure in its italic files. Both subsets map 982 code points. All three sets share byte-identical Regular and Bold files.

| Set | File bytes | SD table pages by style (R/B/I/BI) | Minimum free pages | Glyph log at 32 | Glyph log at 54 |
| --- | ---: | --- | ---: | ---: | ---: |
| A · two | 30,618,148 | 8/8/–/– | 24 | 768 KiB | 1,664 KiB |
| B · full | 61,164,908 | 8/8/8/8 | 40 | rejected | 704 KiB |
| C · compact | 31,192,376 | 8/8/1/1 | 26 | 640 KiB | 1,536 KiB |

The 574,228 extra file bytes over A cost two mapped pages. Outline data stays on the card. The SD style blocks including lookup filters shrink from 470,396 and 472,452 bytes to 58,264 and 58,520 bytes. Each fits within one 65,536-byte page, with only 7,272 and 7,016 bytes of margin. A different font or subset can cross that boundary. At minimum the planner also needs one index page, one pair page, four log pages and two spare pages.

The default partition grants 0x360000 bytes, less 128 KiB for language and 384 KiB for hyphenation, leaving 3,014,656 bytes for fonts. The older 3,473,408-byte scenario gives the same thresholds but a different maximum log. For both budgets, the actual loader on SimNorFlash agreed with fitsStore and planLayout below, at and above the threshold and at 32 and 54 pages. No extra trie pages were reserved in these simulations. Actual flash layout, other mappings, language packs and the device's trie reservation may change headroom.

## Rendering evidence

Each set contributed 1,296 observations across 10, 12, 16 and 18 pt, all four styles and three strings. Repeated characters count separately. C matched B for horizontal advance and line advance throughout. All 376 Western italic observations matched the corresponding B metrics and bitmap hashes. Both italic styles retained AV kerning and the ffi ligature (U+FB03) at all sizes.

All 272 fallback observations matched A's corresponding upright face, including bold. Comparing those same glyphs with B gave 270 different bitmap hashes and 45 different ink boxes. The 48 unique character/weight pairs had identical source outline coordinates, contour ends and flags. One plausible explanation is TtfFont::load passing a different fitting flag for italic faces and measuring references per face. This experiment did not isolate those mechanisms. Different ink bounds can affect punctuation placement even with equal advances.

The word layout test compares line grouping and attachment at four widths using the repository's fixed-width renderer. The benchmark separately exercises real coverage, runs, metrics and rasterization. The HTML strips show individual 2-bit glyphs at their advances. Actual EPUB page counts, contextual shaping, panel contrast and clipping still need device checks.

## Cost on the host

Linux x86-64, Core i7-1165G7, GCC 14.2.0, -O3, pinned to logical CPU 2 after builds completed. The benchmark used the PoC for all families. Medians in microseconds for one mixed sample at 16 pt, ten independent trials per row.

| Set | Free pages | Install | Reopen | Cold | Warm |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 32 | 2,771 | 24.1 | 1,775 | 3.96 |
| C | 32 | 3,046 | 37.4 | 1,218 | 5.19 |
| A | 54 | 3,218 | 28.0 | 1,787 | 3.96 |
| B | 54 | 5,049 | 38.1 | 1,760 | 3.95 |
| C | 54 | 3,526 | 41.7 | 1,213 | 5.18 |

At 32 pages C took about 31% less time than A on a cold mixed pass and 31% more on a warm one. The warm delta was 1.23 µs per sample. These results describe this workload only.

The simulated flash and filesystem reads use host RAM and the OS page cache. The clock measures TtfFontSet construction and installation, a second construction and reopening with installation disabled, then coverage, run selection and glyph lookup across all four styles. The first pass begins with an empty glyph log. Warm time is per pass over 100 repeats with no additional rasterizations. Measurements omit UI, SD bus latency, physical flash operations, full paragraph layout and display refresh. P95 is nearest rank, the maximum of ten trials. See raw.csv for each trial and summary.csv for every combination.

For the mixed sample, C rendered 88 distinct glyphs on a cold pass versus 112 for A and B. Its 24 upright selections reuse glyphs already drawn by the sample. A real book may have a different mix. A warm pass still pays for coverage checks and run boundaries.

| Host bytes, 16 pt mixed | A | B | C |
| --- | ---: | ---: | ---: |
| Set after reopen and body size | 5,256 | 6,536 | 6,536 |
| Install peak | 8,464 | 8,464 | 8,464 |
| Cold draw peak including resident set | 30,608 | 31,888 | 32,264 |
| Planned raster scratch | 21,076 | 21,076 | 21,076 |
| Allocated miss memory including scratch | 25,316 | 25,316 | 25,316 |

The heap tracker measures live C++ new allocations including allocator rounding relative to the pre-load baseline. It excludes the simulated chip, stack and direct malloc. The last two rows are loader counters and overlap the peaks. Subsetting saves mapping pages but keeps four physical style objects. C also retains the mixed sample's run vector. These are Linux x86-64 values. Device logs provide free heap and largest block snapshots, and the boot-wide low watermark.

## Build and validation

The default ESP32-C3 app grew from 6,317,536 to 6,317,984 bytes (+448). PlatformIO reported 67,308 bytes of static RAM for both. Both images passed esptool 5.3.0 checksum and validation hash checks. Both carry the common X3/X4 board tag. The incremental ESP-IDF header still says 15308ab in both files. Use the reader's CMD:VERSION commit field (15308ab8a-dirty or d7affb7b0) and the package checksums. The optional web asset minifier was unavailable in both builds.

Nine host suites passed 3,789 tests. Six additional ruby checks skipped fixtures without ruby. The EPUB round trip preserved the requested Latin and resolved Chinese styles. Unaffected cache identity fixtures remained byte-identical. The serial collector was tested with a pseudo-terminal only. The three ZIP archives and the EPUB reproduced byte for byte.

## Questions for maintainers

1. Should fallback stay in EPUB run selection where metrics and rendering agree, or should a shared shaping layer own it for other formats? A glyph-only retry would miss measurement and shaped glyph IDs.
2. Is an upright, weight-preserving sibling the right default for every partial family? Some scripts may prefer synthetic slant. The PoC deliberately requires both real faces and preserves synthetic italic in two-file families.
3. Does the existing base-plus-overlay grouping suffice for supported scripts? Additional run boundaries may interrupt joining or kerning. Characters outside the Western subset, including typographic quotes, use the upright face if available.
4. Is the warm lookup overhead acceptable on C3? Missing entries can occupy store slots. Inspect log usage, pre-render hits, heap and cold versus warm latency on real books before optimizing.
