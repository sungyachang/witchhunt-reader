# TtfFont (lib/EpdFont/ttf): TrueType families on the glyph store, from the file probe to drawn pages.

add_executable(TtfFontTest
  TtfFamilyTest.cpp
  TtfFontTest.cpp
  TtfRegistryTest.cpp
  RegistryOnDemandTest.cpp
  TtfOpenTypeTest.cpp
  TtfMapsCodepointTest.cpp
  TtfShapingTest.cpp
  ShippedFamiliesTest.cpp
  ${REPO_ROOT}/lib/EpdFont/SdCardFontRegistry.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/TtfFamily.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/TtfFont.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/TtfShaping.cpp
  ${REPO_ROOT}/lib/EpdFont/ShapingFace.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/TtfOpenType.cpp
  # the SDK's OpenType layout readers TtfOpenType uses (the firmware links them through FreeInkOpenType)
  ${REPO_ROOT}/freeink-sdk/libs/font/FreeInkFont/src/Gpos.cpp
  ${REPO_ROOT}/freeink-sdk/libs/font/FreeInkFont/src/Gsub.cpp
  ${REPO_ROOT}/freeink-sdk/libs/font/FreeInkFont/src/KernTable.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/FlashGlyphStore.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/GlyphStoreFormat.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/FontBytes.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/TtfCff.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/TtfCffBlock.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/TtfCffCharString.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/TtfCffLoad.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/TtfFace.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/TtfRasterizer.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/TtfStemFit.cpp
  ${REPO_ROOT}/lib/EpdFont/ttf/third_party/freetype/ftgrays.c
  # the shaper's engine: the install writes each block's CPac with it (TtfFont.cpp), the probe reserves a room only
  # for a font naming one of its scripts (TtfFamily.cpp), and the tests compare that room with its writer
  ${OT_SHAPER_SOURCES}
  ${REPO_ROOT}/lib/EpdFont/EpdFont.cpp
  ${BIDI_MARK_SOURCES}
  ${REPO_ROOT}/lib/EpdFont/EpdFontFamily.cpp
  ${REPO_ROOT}/lib/EpdFont/GlyphFallback.cpp
  ${REPO_ROOT}/lib/Utf8/Utf8.cpp
  ${REPO_ROOT}/test/zip_entry_reader/LoggingStub.cpp
)

# test/shims before lib/hal: the host HalStorage, but the real NorFlash.h. The stdio-backed HalStorage.h of
# test/zip_entry_reader shadows the shims' stub, so TtfRegistryTest scans a family folder as discovery does.
target_include_directories(TtfFontTest PRIVATE
  ${BIDI_MARK_INCLUDES}
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${REPO_ROOT}/test/ttf_rasterizer
  ${REPO_ROOT}/test/glyph_store
  ${REPO_ROOT}/test/ot_shaper_port
  ${REPO_ROOT}/test/complex_shaper
  ${REPO_ROOT}/test/text_shaping  # FixtureShapingFace.h
  ${REPO_ROOT}/test/zip_entry_reader
  ${REPO_ROOT}/test/shims
  ${REPO_ROOT}/lib/hal
  ${REPO_ROOT}/lib/EpdFont
  ${REPO_ROOT}/lib/EpdFont/ttf
  ${REPO_ROOT}/freeink-sdk/libs/font/FreeInkOpenType/include
  ${REPO_ROOT}/lib/Logging
  ${REPO_ROOT}/lib/Memory
  ${REPO_ROOT}/lib/Utf8
  ${OT_SHAPER_INCLUDE_DIR}
  ${REPO_ROOT}/lib/GfxRenderer  # last: only for GlyphRun.h, the records a shaped run is drawn from
)

target_compile_definitions(TtfFontTest PRIVATE
  TTF_FONT_DIR="${REPO_ROOT}/lib/EpdFont/builtinFonts/source"
  TTF_FIXTURE_DIR="${REPO_ROOT}/test/fixtures/fonts"
  INDIC_CORPUS_DIR="${CMAKE_CURRENT_SOURCE_DIR}/data"
  SD_FONTS_DIR="${REPO_ROOT}/assets/sd-fonts"
  SHAPING_FIXTURE_DIR="${REPO_ROOT}/test/complex_shaper/data"
)

target_link_libraries(TtfFontTest PRIVATE
  crosspoint_test_common
  GTest::gtest_main
)

# The sanitizers ttf_rasterizer found for this toolchain (ASan + UBSan on CI's Linux GCC).
target_compile_options(TtfFontTest PRIVATE ${TTF_SANITIZERS})
target_link_options(TtfFontTest PRIVATE ${TTF_SANITIZERS})

gtest_discover_tests(TtfFontTest DISCOVERY_TIMEOUT 60)

# Optional Linux benchmark. Reuse the loader's source list without the test runner or sanitizer overhead.
if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
  get_target_property(loader TtfFontTest SOURCES)
  list(FILTER loader EXCLUDE REGEX "Test[.]cpp$|SdCardFontRegistry[.]cpp$")
  set(poc ${REPO_ROOT}/tools/intra-family)
  add_executable(IntraFamilyBench EXCLUDE_FROM_ALL ${loader} ${poc}/bench.cpp
    ${REPO_ROOT}/lib/Epub/Epub/BackupFont.cpp ${REPO_ROOT}/test/book_metadata_cache/AllocationRefusal.cpp)
  target_include_directories(IntraFamilyBench PRIVATE ${poc} ${REPO_ROOT}/lib/Epub
    ${REPO_ROOT}/test/book_metadata_cache $<TARGET_PROPERTY:TtfFontTest,INCLUDE_DIRECTORIES>)
  target_link_libraries(IntraFamilyBench PRIVATE crosspoint_test_common)
endif()
