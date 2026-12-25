# Native italic with a partial TTF family on X3

Experiment based on Witch Reader `c9df390` and its pinned FreeInk SDK. See [results](RESULTS.md) and the [X3 procedure in Traditional Chinese](X3.zh-TW.md). No fonts or generated binaries belong in Git.

## Reproduce on Linux

Use Python 3.13.5 with fonttools 4.57.0, a C++20 compiler, CMake and Ninja. Use pyserial 3.5 for the physical reader. Supply an existing GenKiMin-EBGaramond checkout with the original TW TTF files under `build/fonts/GenKiMinEBGaramondTW` and OFL.txt. Compare SHA-256 values in the generated manifest before comparing runs.

From the repository root, with a fresh output directory, run

```sh
git submodule update --init --recursive
root=$PWD
out=$root/build/x3-fallback
python3 tools/intra-family/prepare.py "$HOME/Projects/GenKiMin-EBGaramond" "$out"
for group in A B C; do unzip "$out/$group.zip" -d "$out/unpacked"; done
cmake -S test -B build/ifg -G Ninja -DHOST_TEST_OPT=-O3
cmake --build build/ifg --target IntraFamilyBench -j4
mkdir -p "$out/host"
(
  cd "$out/host"
  "$root/build/ifg/ttf_font/IntraFamilyBench" "$out/unpacked/fonts"
  python3 "$root/tools/intra-family/analyze.py" "$out/unpacked/fonts"
)
```

The benchmark overwrites planner.csv, raw.csv and glyphs.csv in its working directory. The analyzer checks the fixture's expected style routing and metrics, compares outlines, and writes summary.csv and samples.html. Use a normal Python interpreter with assertions enabled. Open samples.html locally to compare six strips of reader-rasterized glyphs.

Run regression suites separately with the repository's normal test flags.

```sh
cmake -S test -B build/tests -G Ninja
cmake --build build/tests -j4 --target WordSizeLayoutTest TtfFontTest CjkLayoutTest EpubPipelineTest GlyphProviderTest GlyphFallbackTest SdFontKernTest SdFontIntervalsTest GlyphStoreTest
for suite in WordSizeLayoutTest TtfFontTest CjkLayoutTest EpubPipelineTest GlyphProviderTest GlyphFallbackTest SdFontKernTest SdFontIntervalsTest GlyphStoreTest; do
  "$(find build/tests -name "$suite" -type f)" || exit 1
done
```

For firmware, use the **default** environment in platformio.ini. Follow the pioarduino 6.1.19 pins for both outer and nested builds in .github/workflows/ci.yml. With a dedicated PlatformIO core directory, its penv can serve as the outer environment too. The baseline source is commit `15308ab` (load/probe logging only). Build that revision and the PoC at `d7affb7` in separate checkouts with their submodules initialized. In each, run `pio run -e default -j 6` and keep `.pio/build/default/firmware.bin` under a distinct name. The C3 app is tagged x4 for both X3 and X4. The serial test API is enabled. The bundled baseline reports a dirty checkout because host tests were being prepared during its build. Its device sources match the logging-only commit. Build metadata and timestamps may differ on rebuild.

## Boundaries

- The EPUB parser already asks BackupFont for runs when an SD body font is selected. Only the TTF style provider opts in, and only when both requested and upright styles have physical files. This also covers outline fonts handled by that provider. Only GenKiMin TW was measured. The code does not inspect family names.
- Coverage is tested for the base and its following overlay marks. Printable ASCII is assumed present, as in the existing fast path. Default ignorables follow existing rules. This is not full grapheme or script segmentation.
- The effective style drops only the italic bit. Token offsets, explicit decorations and the original font slot survive. If both faces lack coverage, existing backup and replacement rules still apply. A layout key marker for native TTF sizes with backup enabled triggers new pagination. Section format 148 stays readable. Glyph store records already identify the actual style.
- Calls that bypass BackupFont, unloaded fonts, UI text and allocation failure of the backup helper are outside this experiment. The renderer and the planner have no new fallback policy. The device log counts resolved clusters per helper lifetime, including repeated layout work.
