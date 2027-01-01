"""OG 이미지: SVG를 직접 써서 public/og/에 저장하고, PyMuPDF로 1200×630 PNG로 굽는다."""
from __future__ import annotations

import html
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=FutureWarning)

PAPER = "#F7F5F0"
INK = "#141413"
RED = "#D9381E"
MUTED = "#5c5a54"
FONT = "Noto Sans CJK KR"


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def og_svg(item: dict, edition: dict) -> str:
    big = item["big"]
    n = len(big)
    size = 108 if n <= 11 else (88 if n <= 15 else (72 if n <= 21 else 58))
    mid = item.get("mid", "")
    small = item.get("small", "")
    tag = item.get("tag", "RACE BIB")
    top_right = f"GENRANK.COM · {edition['week_start']} · v{edition['methodology_version']}"
    # mid line may need two lines if long
    mid_lines = item.get("mid_lines") or [mid]
    mid_svg = "".join(
        f'<text x="64" y="{372 + i * 54}" font-family="{FONT}" font-size="40" font-weight="700" fill="{RED}">{esc(m)}</text>'
        for i, m in enumerate(mid_lines)
    )
    small_y = 372 + len(mid_lines) * 54 + 22
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
<rect width="1200" height="630" fill="{PAPER}"/>
<rect x="0" y="0" width="1200" height="10" fill="{INK}"/>
<text x="64" y="64" font-family="{FONT}" font-size="24" font-weight="700" fill="{INK}">완주 전 마지막 한 줄</text>
<text x="1136" y="64" text-anchor="end" font-family="{FONT}" font-size="22" font-weight="500" fill="{MUTED}">{esc(top_right)}</text>
<line x1="64" y1="92" x2="1136" y2="92" stroke="{INK}" stroke-width="2"/>
<text x="64" y="150" font-family="{FONT}" font-size="22" font-weight="700" letter-spacing="4" fill="{RED}">{esc(tag)}</text>
<text x="60" y="{300}" font-family="{FONT}" font-size="{size}" font-weight="800" letter-spacing="-2" fill="{INK}">{esc(big)}</text>
{mid_svg}
<text x="64" y="{small_y}" font-family="{FONT}" font-size="26" font-weight="400" fill="{MUTED}">{esc(small)}</text>
<line x1="0" y1="556" x2="1200" y2="556" stroke="{INK}" stroke-width="2" stroke-dasharray="10 8"/>
<circle cx="46" cy="556" r="16" fill="{PAPER}"/>
<circle cx="1154" cy="556" r="16" fill="{PAPER}"/>
<text x="64" y="602" font-family="{FONT}" font-size="22" font-weight="700" fill="{INK}">BIB {esc(edition['iso_week'])} · 42.195 KM</text>
<text x="1136" y="602" text-anchor="end" font-family="{FONT}" font-size="22" font-weight="400" fill="{MUTED}">Source: GenRank.com · 공식 요강 별도 정리</text>
</svg>'''


def write_og(out_dir: Path, items: list[dict], edition: dict) -> None:
    import fitz  # PyMuPDF

    out_dir.mkdir(parents=True, exist_ok=True)
    for item in items:
        svg = og_svg(item, edition)
        svg_path = out_dir / f"{item['name']}.svg"
        svg_path.write_text(svg, encoding="utf-8")
        doc = fitz.open(stream=svg.encode("utf-8"), filetype="svg")
        page = doc[0]
        pix = page.get_pixmap(matrix=fitz.Matrix(1, 1))
        pix.save(str(out_dir / f"{item['name']}.png"))
        doc.close()
