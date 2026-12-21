#!/usr/bin/env python3
"""Draws assets/memory.svg from data/memory.json. Standard library only:  python3 tools/make_charts.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STYLE = """<style>
text{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;fill:#191919}.dim{fill:#666}.bg{fill:#fff}.voice{fill:#257de0}.model{fill:#f47230}.axis{stroke:#d9d9d9}.limit{stroke:#666;stroke-width:1.5;stroke-dasharray:6 4}
@media (prefers-color-scheme:dark){text{fill:#efefef}.dim{fill:#9c9c9c}.bg{fill:#191919}.voice{fill:#338ced}.model{fill:#e76624}.axis{stroke:#3a3a3a}.limit{stroke:#9c9c9c}}
</style>"""
LEFT, TOP, SCALE, BAR, STEP = 190, 104, 26, 24, 62


def bar(x, y, width, cls, last):
    """Square where it starts or meets the next one, rounded at the end of the data."""
    r = 4 if last else 0
    return (f'<path class="{cls}" d="M{x:.1f} {y}h{width - r:.1f}' + (f"a{r} {r} 0 0 1 {r} {r}v{BAR - 2 * r}a{r} {r} 0 0 1 -{r} {r}" if r else f"v{BAR}") + f'H{x:.1f}z"/>')


def draw(data):
    rows, limit = data["rows"], data["limit_gb"]
    height = TOP + STEP * len(rows) + 42
    bottom = TOP + STEP * len(rows) - 8
    told = "; ".join(f"{r['label']}: " + " plus ".join(f"{n} {r[k]} GB" for k, n in (("voice", "voice"), ("model", "language model")) if r[k]) for r in rows)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 {height}" role="img" aria-label="Memory needed by two AI models on a {limit} GB Mac. {told}.">', STYLE,
           f'<rect class="bg" width="760" height="{height}" rx="8"/>', '<text x="24" y="34" font-size="17" font-weight="600">Two AI models on a 16 GB Mac, before and after</text>',
           '<rect class="voice" x="24" y="52" width="12" height="12" rx="2"/><text x="42" y="63" font-size="13">Voice</text>',
           '<rect class="model" x="96" y="52" width="12" height="12" rx="2"/><text x="114" y="63" font-size="13">Language model</text>']
    for gb in (0, 5, 10, 15):
        x = LEFT + gb * SCALE
        out += [f'<line class="axis" x1="{x}" y1="{TOP - 12}" x2="{x}" y2="{bottom}"/>', f'<text class="dim" x="{x}" y="{bottom + 20}" font-size="12" text-anchor="middle">{gb}{" GB" if gb == 15 else ""}</text>']
    for i, r in enumerate(rows):
        y, x = TOP + i * STEP, LEFT
        out += [f'<text x="24" y="{y + 11}" font-size="14" font-weight="600">{r["label"]}</text>', f'<text class="dim" x="24" y="{y + 28}" font-size="12">{r["note"]}</text>']
        parts = [(k, r[k]) for k in ("voice", "model") if r[k]]
        for j, (kind, gb) in enumerate(parts):
            last = j == len(parts) - 1
            out.append(bar(x, y, gb * SCALE - (0 if last else 2), kind, last))
            x += gb * SCALE
        out.append(f'<text x="{x + 8:.1f}" y="{y + 17}" font-size="14" font-weight="600">{sum(g for _, g in parts):g}</text>')
    x = LEFT + limit * SCALE
    out += [f'<line class="limit" x1="{x}" y1="{TOP - 18}" x2="{x}" y2="{bottom}"/>', f'<text class="dim" x="{x}" y="{TOP - 24}" font-size="12" text-anchor="middle">All the memory there is: {limit} GB</text>', "</svg>"]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    (ROOT / "assets/memory.svg").write_text(draw(json.loads((ROOT / "data/memory.json").read_text())))
    print("assets/memory.svg")
