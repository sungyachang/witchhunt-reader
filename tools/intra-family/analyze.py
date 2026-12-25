"""Validate the three samples, compare outlines, and summarize the CSV files in cwd."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

from fontTools.ttLib import TTFont


def read(name):
    with open(name, newline="") as f:
        yield from csv.DictReader(f)


def summarize():
    groups = defaultdict(list)
    metrics = ["install_us", "reopen_us", "cold_us", "warm_us"]
    other = ["resident_B", "install_peak_B", "draw_peak_B", "scratch_B", "miss_B", "renders", "upright"]
    for row in read("raw.csv"):
        groups[tuple(row[k] for k in ("case", "pages", "pt", "text"))].append(row)
    assert len(groups) == 60
    with open("summary.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["case", "pages", "pt", "text"] + [k + s for k in metrics for s in ("_median", "_p95")] + other)
        for key, rows in groups.items():
            assert len(rows) == 10
            stats = []
            for field in metrics:
                values = sorted(float(r[field]) for r in rows)
                stats.extend([round(median(values), 3), values[-1]])  # nearest rank, n=10
            writer.writerow([*key, *stats, *[median(int(r[k]) for r in rows) for k in other]])
            if key[0] == "C" and key[1] == "54":
                for r, ref in zip(rows, groups[("B", *key[1:])], strict=True):
                    for style in ("italic", "bolditalic"):
                        assert r[f"AV_{style}_fp4"] == ref[f"AV_{style}_fp4"]
                        assert r[f"ffi_{style}_cp"] == ref[f"ffi_{style}_cp"] == "64259"


def visual(rows):
    # Show the reader's exact coverage samples at integer scale, without using browser fonts.
    panels = []
    for style in ("2", "3"):
        for key in "ABC":
            glyphs = [[int(r[k]) for k in ("left", "top", "width", "advance_fp4")] + [r["pixels"]]
                      for r in rows[key] if r["pixels"] and r["requested"] == style]
            panels.append([key + ("   Italic" if style == "2" else "   Bold Italic"), glyphs])
    Path("samples.html").write_text("""<!doctype html><meta charset="utf-8"><title>X3 glyph comparison</title>
<style>body{font:16px system-ui;margin:2rem}canvas{display:block;image-rendering:pixelated;width:1700px}</style>
<h1>GenKiMin × EB Garamond · 16 pt</h1>
<p>A synthetic · B full · C compact. Individual glyphs at their advances, without pair kerning or line layout.</p>
<script>
for (const [label,glyphs] of """ + json.dumps(panels) + """) {
 const h=document.createElement('strong'), c=document.createElement('canvas');
 h.textContent=label; c.width=850; c.height=52; document.body.append(h,c);
 const ctx=c.getContext('2d'); let pen=64;
 for (const [left,top,w,advance,pixels] of glyphs) {
  for(let i=0;i<pixels.length;i++){
   ctx.fillStyle=['#fff','#aaa','#555','#000'][pixels[i]];
   ctx.fillRect(Math.round(pen/16)+left+i%w,36-top+Math.floor(i/w),1,1);
  }
  pen+=advance;
 }
}
</script>""")


def compare(root):
    rows = defaultdict(list)
    for row in read("glyphs.csv"):
        rows[row["case"]].append(row)
    fields = "advance_fp4 left top width height bitmap_fnv1a advance_y".split()

    def metrics(r):
        return tuple(r[k] for k in fields)

    def key(r):
        return r["pt"], r["actual"], r["cp"]

    upright = {key(r): metrics(r) for r in rows["A"] if int(r["actual"]) < 2}
    changed = boxes = fallback = native = 0
    pairs = set()
    for a, b, c in zip(rows["A"], rows["B"], rows["C"], strict=True):
        assert all(a[k] == b[k] == c[k] for k in ("pt", "requested", "text", "cp"))
        assert a["actual"] == b["actual"] == b["requested"]
        assert b["advance_fp4"] == c["advance_fp4"] and b["advance_y"] == c["advance_y"]
        cp, s = int(c["cp"]), int(c["requested"])
        if s >= 2 and cp >= 0x3000:
            assert int(c["actual"]) == s - 2 and metrics(c) == upright[key(c)]
            pairs.add((cp, s))
            fallback += 1
        else:
            assert c["actual"] == b["actual"] and metrics(b) == metrics(c)
            if s >= 2:
                native += 1
        changed += b["bitmap_fnv1a"] != c["bitmap_fnv1a"]
        boxes += metrics(b)[1:5] != metrics(c)[1:5]
    assert changed <= fallback and native and fallback
    fonts = [TTFont(next(root.glob(f"*-B/*-{s}.ttf"))) for s in ("Regular", "Bold", "Italic", "BoldItalic")]

    def outline(f, cp):
        glyph = f["glyf"][f.getBestCmap()[cp]]
        return glyph.getCoordinates(f["glyf"])

    different = sum(outline(fonts[s], cp) != outline(fonts[s - 2], cp) for cp, s in pairs)
    print(f"Per case {len(rows['C'])} glyphs. Native italic {native}, upright fallback {fallback}.")
    print(f"B vs C: different bitmap hashes {changed}, ink boxes {boxes}, advance differences 0.")
    print(f"Different source outlines among fallback pairs: {different}/{len(pairs)}.")
    visual(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("fonts", type=Path)
    summarize()
    compare(parser.parse_args().fonts)
