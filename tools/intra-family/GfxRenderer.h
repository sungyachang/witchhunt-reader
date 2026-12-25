#pragma once

#include <EpdFontFamily.h>
#include <GlyphProvider.h>

// Host adapter for BackupFont. Any use of the external backup fails the benchmark.
class GfxRenderer {
 public:
  EpdFontFamily family;
  bool hasGlyph(int id, uint32_t cp, EpdFontFamily::Style style) const { return id == 1 && family.hasGlyph(cp, style); }
  bool hasNativeItalic(int id, EpdFontFamily::Style style) const {
    return id == 1 && family.getData(style)->provider->hasNativeItalic(style & 3);
  }
};
