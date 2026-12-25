// Linux host benchmark. Flash is simulated, font reads go through the filesystem.
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <set>
#include <stdexcept>

#include "AllocationRefusal.h"
#include "Epub/BackupFont.h"
#include "GfxRenderer.h"
#include "SimNorFlash.h"
#include "TtfFamily.h"
#include "TtfFont.h"
#include "Utf8.h"

namespace {
using Clock = std::chrono::steady_clock;
using Style = EpdFontFamily::Style;
// partitions.csv minus the language and hyphenation slots in FlashFontPartition.h.
constexpr uint32_t x3 = 0x360000 - (128 + 384) * 1024;
constexpr uint32_t historical = 3473408;
constexpr uint8_t identity[glyphstore::kIdentityBytes] = {1};  // one isolated flash per trial

void require(bool ok, const char* msg) {
  if (!ok) throw std::runtime_error(msg);
}

struct File {
  std::ifstream stream;
  bool seekSet(uint32_t offset) { return bool(stream.seekg(offset)); }
  int read(void* dst, uint32_t size) {
    stream.read(static_cast<char*>(dst), size);
    return static_cast<int>(stream.gcount());
  }
};

struct Input {
  File files[4];
  TtfFontSet::Files sources[1]{};
  glyphstore::PlanInput plan{};
  uint32_t minimum = 1;

  Input(const std::filesystem::path& root, char key, uint32_t budget) {
    uint32_t flash[4]{};
    const std::string name = "GenKiMinEBGaramondTW";
    const char* styles[] = {"Regular", "Bold", "Italic", "BoldItalic"};
    plan.usableBytes = budget;
    plan.styleCount = key == 'A' ? 2 : 4;
    ttf::FileProbe probes[4]{};
    for (int s = 0; s < plan.styleCount; ++s) {
      const auto path = root / (name + "-" + key) / (name + "-" + styles[s] + ".ttf");
      files[s].stream.open(path, std::ios::binary);
      sources[0][s] = ttf::fileSource(files[s], std::filesystem::file_size(path));
      auto& p = probes[s];
      p = ttf::probeFile(sources[0][s]);
      require(p.style == s && !p.variable && p.sdBytes < ttf::kSdBytesUnknown, "probe");
      flash[s] = p.flashBytes;
      plan.styleMode[s] = glyphstore::kModeSd;
      plan.styleBytes[s] = p.sdBytes;
    }
    int chosen[4];
    require(ttf::assignStyles(probes, plan.styleCount, chosen), "assign");
    for (int s = 0; s < plan.styleCount; ++s) require(chosen[s] == s, "wrong style");
    while (!ttf::fitsStore(flash, plan.styleBytes, plan.styleCount, budget, minimum)) {
      require(++minimum <= 64, "no fit");
    }
  }
};

double elapsed(Clock::time_point start) {
  return std::chrono::duration<double, std::micro>(Clock::now() - start).count();
}

struct Sample {
  const char* label;
  std::string word;
};

const Sample samples[] = {{"latin", "AVATARofficefficaféQaz123"},
                          {"chinese", "臺灣繁體中文閱讀測試，春天。漢字排版與換行！"},
                          {"mixed", "臺灣AVATAR，漢字office。閱讀「café」與Qaz123！"}};

int draw(TtfFont& font, BackupFont& backup, const Sample& sample, std::ostream* trace, char key) {
  int upright = 0;
  for (uint8_t s = 0; s < 4; ++s) {
    const auto runs = backup.runsOf(sample.word, static_cast<Style>(s), 0);
    const auto* begin = reinterpret_cast<const unsigned char*>(sample.word.c_str());
    auto* p = begin;
    size_t run = 0;
    while (*p) {
      while (run + 1 < runs.size() && runs[run + 1].at <= size_t(p - begin)) ++run;
      require(runs.empty() || !runs[run].backup, "external backup");
      const uint8_t actual = runs.empty() ? s : static_cast<uint8_t>(runs[run].style);
      const uint32_t cp = utf8NextCodepoint(&p);
      if (actual != s) ++upright;
      const EpdGlyph* g = font.glyph(actual, cp);
      require(g != nullptr, "missing glyph");
      if (trace) {
        const uint8_t* bits = nullptr;
        if (!font.ownsBitmap(g, bits)) bits = font.font(actual)->data->bitmap + g->dataOffset;
        *trace << key << "," << int(font.bodySize()) << ',' << sample.label << ',' << int(s) << ',' << int(actual)
               << ',' << cp << ',' << g->advanceX << ',' << int(g->left) << ',' << int(g->top) << ',' << int(g->width)
               << ',' << int(g->height) << ',' << glyphstore::fnv1a(bits, g->dataLength) << ','
               << int(font.font(actual)->data->advanceY) << ',';
        if (font.bodySize() == 16 && std::string_view(sample.label) == "mixed") {
          for (int i = 0; i < g->width * g->height; ++i) *trace << ((bits[i / 4] >> (6 - 2 * (i % 4))) & 3);
        }
        *trace << '\n';
      }
    }
  }
  return upright;
}

void trial(Input& in, char key, uint32_t pages, int pt, int repeat, const Sample& sample, std::ostream& out,
           std::ostream& trace) {
  SimNorFlash flash(in.plan.usableBytes, pages);
  const auto base = heapLiveBytes();
  resetHeapPeak();
  auto start = Clock::now();
  auto set = std::make_unique<TtfFontSet>(flash);
  require(set->load(in.sources, 1, identity), "install");
  const double install = elapsed(start);
  const auto installPeak = heapPeakBytes() - base;
  set.reset();
  start = Clock::now();
  set = std::make_unique<TtfFontSet>(flash);
  require(set->load(in.sources, 1, identity, {}, TtfFontSet::Install::Never), "reopen");
  const double reopen = elapsed(start);
  auto& font = *set->font(0);
  require(font.setBodySize(pt), "size");
  const auto resident = heapLiveBytes() - base;
  GfxRenderer gfx{EpdFontFamily(font.font(0), font.font(1), font.font(2), font.font(3))};
  for (auto style : {EpdFontFamily::ITALIC, EpdFontFamily::BOLD_ITALIC}) {
    require(gfx.hasNativeItalic(1, style) == (key != 'A'), "native style");
    require(font.slanted(style) == (key == 'A'), "synthetic style");
  }
  BackupFont backup(gfx, 1, nullptr, 2, {});
  resetHeapPeak();
  start = Clock::now();
  const int count = draw(font, backup, sample, nullptr, key);
  const double cold = elapsed(start);
  const auto peak = heapPeakBytes() - base;
  const auto renders = font.renders();
  start = Clock::now();
  for (int i = 0; i < 100; ++i) draw(font, backup, sample, nullptr, key);
  const double warm = elapsed(start) / 100;
  require(font.renders() == renders && !font.ringMode(), "warm miss");
  const char* rest = "fi";
  const char* boldRest = "fi";
  const auto boldLig = font.font(3)->applyLigatures('f', boldRest);
  const auto lig = font.font(2)->applyLigatures('f', rest);
  out << key << ',' << pages << ',' << pt << ',' << sample.label << ',' << repeat << ',' << install << ',' << reopen
      << ',' << cold << ',' << warm << ',' << resident << ',' << installPeak << ',' << peak << ','
      << set->scratchBytes() << ',' << set->missMemoryBytes() << ',' << renders << ',' << count << ','
      << int(font.kerning(2, 'A', 'V')) << ',' << lig << ',' << int(font.kerning(3, 'A', 'V')) << ',' << boldLig
      << '\n';
  if (!repeat && pages == 54) draw(font, backup, sample, &trace, key);
}
}  // namespace

int main(int argc, char** argv) {
  if (argc != 2) return 1;
  std::ofstream plan("planner.csv"), raw("raw.csv"), trace("glyphs.csv");
  plan << "case,store_B,min_pages,pages,loaded,remaining,regular_B,bold_B,italic_B,bolditalic_B,index_B,pair_B,log_B\n";
  raw << "case,pages,pt,text,trial,install_us,reopen_us,cold_us,warm_us,resident_B,install_peak_B,draw_peak_B,"
         "scratch_B,miss_B,renders,upright,AV_italic_fp4,ffi_italic_cp,AV_bolditalic_fp4,ffi_bolditalic_cp\n";
  trace << "case,pt,text,requested,actual,cp,advance_fp4,left,top,width,height,bitmap_fnv1a,advance_y,pixels\n";
  for (char key : std::string("ABC")) {
    for (auto budget : {historical, x3}) {
      Input input(argv[1], key, budget);
      const uint32_t m = input.minimum;
      for (uint32_t pages : std::set<uint32_t>{m - 1, m, m + 1, 32, 54}) {
        input.plan.freeMapPages = pages;
        glyphstore::Layout layout{};
        const bool fits = glyphstore::planLayout(input.plan, layout);
        SimNorFlash flash(budget, pages);
        TtfFontSet set(flash);
        const bool loaded = set.load(input.sources, 1, identity);
        require(loaded == fits && fits == (pages >= m), "planner mismatch");
        const auto& g = layout.geometry;
        plan << key << ',' << budget << ',' << m << ',' << pages << ',' << loaded << ',' << flash.freeMapPages();
        for (int s = 0; s < 4; ++s) plan << ',' << input.plan.styleBytes[s];
        plan << ',' << g.pairOffset - g.indexOffset << ',' << g.logOffset - g.pairOffset << ',' << g.logSize
             << std::endl;
        if (budget != x3 || !loaded || (pages != 32 && pages != 54)) continue;
        for (int pt : {10, 12, 16, 18})
          for (auto& sample : samples)
            for (int i = 0; i < 10; ++i) trial(input, key, pages, pt, i, sample, raw, trace);
      }
    }
  }
  require(plan.good() && raw.good() && trace.good(), "output");
}
