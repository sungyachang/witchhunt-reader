"""Build deterministic SD packages and a bilingual, self-contained EPUB 3 fixture."""
import argparse
import hashlib
import io
import json
import platform
import unicodedata
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

import fontTools
from fontTools import subset
from fontTools.ttLib import TTFont

FAMILY = "GenKiMinEBGaramondTW"
STYLES = ("Regular", "Bold", "Italic", "BoldItalic")


def write(z, name, data, method=ZIP_DEFLATED):
    z.writestr(ZipInfo(name), data, compress_type=method)


def western(cp):
    # Follow GenKiMin-EBGaramond's donor selection in tools/build_font.py.
    char = chr(cp)
    return (32 <= cp <= 126 or 0x300 <= cp <= 0x36F or
            (unicodedata.category(char).startswith("L") and "LATIN" in unicodedata.name(char, "")))


def compact(raw):
    font = TTFont(io.BytesIO(raw), recalcTimestamp=False)
    cmap = font.getBestCmap()
    keep = {cp for cp in cmap if western(cp)}
    advances = {cp: font["hmtx"][cmap[cp]][0] for cp in keep}
    opts = subset.Options()
    opts.layout_features = ["*"]
    selector = subset.Subsetter(options=opts)
    selector.populate(unicodes=keep)
    selector.subset(font)
    output = io.BytesIO()
    font.save(output)
    small = TTFont(io.BytesIO(output.getvalue()))
    actual = small.getBestCmap()
    assert actual.keys() == keep and set(range(32, 127)) <= keep
    assert all(small["hmtx"][actual[cp]][0] == width for cp, width in advances.items())
    assert {"GPOS", "GSUB", "GDEF"} <= set(small.keys())
    return output.getvalue()


def epub(path):
    sample = "AVATAR office ffi café é Q &amp; f 123"
    mixed = "臺灣AVATAR，漢字office。閱讀「café」與é！"
    chapters = [("Four styles", "<p>" + mixed + "</p><p><b>" + mixed + "</b></p>"
                 "<p><i>" + mixed + "</i></p><p><b><i>" + mixed + "</i></b></p>"
                 '<p style="font-style: italic">標點（ABC）<strong>粗體Bold</strong>。</p>'
                 '<p><em><u>底線italic</u>、<span style="font-size:125%">大小Size</span></em></p>'),
                ("Latin", sample), ("Chinese", "繁體中文閱讀測試，臺灣的春天。漢字排版與換行！"),
                ("Mixed", mixed)]
    items, spine, links = [], [], []
    with ZipFile(path, "w") as z:
        write(z, "mimetype", "application/epub+zip", ZIP_STORED)
        write(z, "META-INF/container.xml", '''<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>''')
        for i, (title, content) in enumerate(chapters):
            if i:
                content = "".join(f"<p>{j:02d} <i>{content}</i> <b><i>{content}</i></b></p>" for j in range(1, 41))
            name = f"c{i}.xhtml"
            write(z, name, f'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>{title}</title></head>'
                  f'<body><h2>{title}</h2>{content}</body></html>')
            items.append(f'<item id="s{i}" href="{name}" media-type="application/xhtml+xml"/>')
            spine.append(f'<itemref idref="s{i}"/>')
            links.append(f'<li><a href="{name}">{title}</a></li>')
        write(z, "nav.xhtml", f'''<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>Contents</title></head><body><nav epub:type="toc"><ol>{"".join(links)}</ol></nav></body></html>''')
        write(z, "book.opf", f'''<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:uuid:f562ae07-e35b-47bc-99fa-b46bd1ba9a60</dc:identifier>
<dc:title>X3 Intra-family fallback</dc:title><dc:language>zh-TW</dc:language>
<meta property="dcterms:modified">2026-12-25T00:00:00Z</meta></metadata>
<manifest><item id="nav" properties="nav" href="nav.xhtml" media-type="application/xhtml+xml"/>
{"".join(items)}</manifest><spine>{"".join(spine)}</spine></package>''')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("project", type=Path, help="GenKiMin-EBGaramond checkout")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    src = args.project / "build/fonts" / FAMILY
    files = [(src / f"{FAMILY}-{s}.ttf").read_bytes() for s in STYLES]
    manifest = {"fontTools": fontTools.version, "python": platform.python_version(),
                "unicode": unicodedata.unidata_version, "source": str(src.relative_to(args.project))}
    for key, data in [("A", files[:2]), ("B", files), ("C", files[:2] + list(map(compact, files[2:])))]:
        manifest[key] = {}
        with ZipFile(args.output / f"{key}.zip", "w") as z:
            folder = f"fonts/{FAMILY}-{key}/"
            write(z, folder + "OFL.txt", (args.project / "OFL.txt").read_bytes())
            for index, raw in enumerate(data):
                font = TTFont(io.BytesIO(raw))
                assert font["head"].macStyle & 3 == index
                name = f"{FAMILY}-{STYLES[index]}.ttf"
                write(z, folder + name, raw)
                manifest[key][name] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                                           coverage=len(font.getBestCmap()))
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    epub(args.output / "fallback.epub")


if __name__ == "__main__":
    main()
