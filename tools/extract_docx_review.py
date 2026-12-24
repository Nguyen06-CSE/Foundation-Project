#!/usr/bin/env python3
"""Extract a DOCX into a stable, review-friendly text/table/image bundle."""
from pathlib import Path
from zipfile import ZipFile
import shutil
import sys
from docx import Document
from docx.oxml.ns import qn

def clean(s: str) -> str:
    return " ".join((s or "").replace("\xa0", " ").split())

def cell_text(cell):
    return clean(" ".join(p.text for p in cell.paragraphs))

def main(src, out):
    src, out = Path(src), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    doc = Document(str(src))
    # preserve original media for later figure inspection
    media = out / "media"
    media.mkdir(exist_ok=True)
    with ZipFile(src) as z:
        for name in z.namelist():
            if name.startswith("word/media/") and not name.endswith("/"):
                target = media / Path(name).name
                target.write_bytes(z.read(name))

    lines = []
    lines.append(f"# Extracted report\n\nSource: `{src}`\n\n")
    lines.append("## Extraction summary\n\n")
    lines.append(f"Paragraphs: {len(doc.paragraphs)}; tables: {len(doc.tables)}; sections: {len(doc.sections)}.\n\n")
    lines.append("## Ordered body map\n\n")
    body = doc.element.body
    pnum = tnum = inum = 0
    para_to_idx = {}
    for idx, child in enumerate(body.iterchildren()):
        tag = child.tag.split('}')[-1]
        if tag == 'p':
            pnum += 1
            # get corresponding python-docx paragraph by identity
            p = next((x for x in doc.paragraphs if x._p is child), None)
            txt = clean(p.text if p else ''.join(child.itertext()))
            style = p.style.name if p else ''
            # image relationship ids embedded in drawing nodes
            embeds = [x for x in child.iter() if x.tag.endswith('}blip')]
            relids = [x.get(qn('r:embed')) for x in embeds if x.get(qn('r:embed'))]
            marker = ''
            if relids:
                inum += len(relids)
                marker = ' [IMAGE_REL ' + ','.join(relids) + ']'
            lines.append(f"### P{pnum} [body {idx}] [{style}]\n\n{txt}{marker}\n\n")
            para_to_idx[id(child)] = pnum
        elif tag == 'tbl':
            tnum += 1
            tbl = next((x for x in doc.tables if x._tbl is child), None)
            lines.append(f"### T{tnum} [body {idx}]\n\n")
            if tbl:
                rows = [[cell_text(c) for c in row.cells] for row in tbl.rows]
                if rows:
                    n = max(len(r) for r in rows)
                    rows = [r + ['']*(n-len(r)) for r in rows]
                    lines.append('| ' + ' | '.join(rows[0]) + ' |\n')
                    lines.append('| ' + ' | '.join(['---']*n) + ' |\n')
                    for r in rows[1:]:
                        lines.append('| ' + ' | '.join(r) + ' |\n')
            lines.append('\n')
    (out / 'body_map.md').write_text(''.join(lines), encoding='utf-8')

    # Flat text for search and model context, with explicit paragraph/table ids.
    flat = []
    for line in lines:
        flat.append(line)
    (out / 'extracted.md').write_text(''.join(flat), encoding='utf-8')
    # Metadata and section/header/footer text
    meta = [f"core title: {doc.core_properties.title}", f"subject: {doc.core_properties.subject}",
            f"author: {doc.core_properties.author}", f"keywords: {doc.core_properties.keywords}"]
    for si, sec in enumerate(doc.sections, 1):
        meta.append(f"section {si}: page_width={sec.page_width}, page_height={sec.page_height}, margins={sec.top_margin},{sec.bottom_margin},{sec.left_margin},{sec.right_margin}")
        for label, hf in [('header', sec.header), ('footer', sec.footer)]:
            vals = [clean(p.text) for p in hf.paragraphs if clean(p.text)]
            if vals: meta.append(f"section {si} {label}: " + ' | '.join(vals))
    (out / 'metadata.txt').write_text('\n'.join(meta) + '\n', encoding='utf-8')
    print(f"Wrote {out / 'body_map.md'}; paragraphs={pnum}, tables={tnum}, media={len(list(media.iterdir()))}")

if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: extract_docx_review.py INPUT.docx OUTPUT_DIR')
    main(sys.argv[1], sys.argv[2])
