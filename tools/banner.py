"""Draw docs/assets/banner-{dark,light}.svg, both with a transparent background.

Original artwork: a pixel spider on a thread, reading a page.
"""
import math, os
W, H = 1600, 600
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "assets")
RED = "#e0142a"
# Theme: text, thread, page, kept line, dropped line.
THEMES = {"dark": ("#fff4f2", "#ff8a8f", "#2a0a0f", "#fff4f2", "#6b2530"), "light": ("#1c0509", "#b30f21", "#fbe9ea", "#1c0509", "#e3b4b8")}
F = {"b": "10000 10000 11110 10001 10001 10001 11110", "l": "01100 00100 00100 00100 00100 00100 01110",
     "o": "00000 00000 01110 10001 10001 10001 01110", "d": "00001 00001 01111 10001 10001 10001 01111",
     "s": "00000 00000 01111 10000 01110 00001 11110", "c": "00000 00000 01111 10000 10000 10000 01111",
     "r": "00000 00000 10110 11001 10000 10000 10000", "a": "00000 00000 01110 00001 01111 10001 01111",
     "p": "00000 00000 11110 10001 10001 10001 11110 10000 10000", "e": "00000 00000 01110 10001 11111 10000 01110"}
SPIDER = """
..#.........#..
.#..#.....#..#.
.#.#..###..#.#.
.#..#######..#.
..##.#####.##..
....#o###o#....
.###########.##
#...#######...#
#.##.#####.##.#
.#..#######..#.
.#.##.....##.#.
..#..#...#..#..
""".strip().splitlines()
# Mirror the left half so the spider is symmetric.
SPIDER = [r[:8] + r[:7][::-1] for r in SPIDER]
for name, (TEXT, THREAD, PAGE, KEPT, DROPPED) in THEMES.items():
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="blood-scraper">']
    box = lambda x, y, w, h, c, a=1: o.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{c}"' + (f' opacity="{a}"' if a < 1 else "") + "/>")
    def text(s, x, y, p, c):
        for ch in s:
            for r, row in enumerate(F[ch].split()):
                for k, v in enumerate(row):
                    if v == "1": box(x + k * p, y + r * p, p - 2, p - 2, c)
            x += 6 * p
    # Web: straight spokes and rings from the top right corner.
    cx, cy = W, 0
    ang = [math.radians(90 + i * 15) for i in range(7)]
    for a in ang: o.append(f'<line x1="{cx}" y1="{cy}" x2="{cx + 900 * math.cos(a):.0f}" y2="{cy + 900 * math.sin(a):.0f}" stroke="{RED}" stroke-width="2" opacity=".35"/>')
    for r in range(110, 900, 95):
        pts = " ".join(f"{cx + r * math.cos(a):.0f},{cy + r * math.sin(a):.0f}" for a in ang)
        o.append(f'<polyline points="{pts}" fill="none" stroke="{RED}" stroke-width="2" opacity=".35"/>')
    text("blood", 90, 150, 17, RED)
    text("scraper", 90, 310, 17, TEXT)
    # Page: kept lines are bright, dropped lines are dim, each with a mark in the margin.
    px, py = 1030, 330
    box(px, py, 440, 240, PAGE); box(px, py, 440, 6, RED)
    for i, (w, keep) in enumerate([(250, 1), (340, 1), (300, 1), (180, 0), (330, 1), (220, 0)]):
        y = py + 36 + i * 32
        box(px + 28, y, 14, 14, RED if keep else DROPPED); box(px + 62, y, w, 14, KEPT if keep else DROPPED)
    q, sx = 14, px + 220 - 7.5 * 14
    box(px + 219, 0, 3, 150, THREAD)
    for r, row in enumerate(SPIDER):
        for k, v in enumerate(row):
            if v == "#": box(sx + k * q, 148 + r * q, q - 1, q - 1, RED)
    o.append("</svg>")
    open(os.path.join(OUT, f"banner-{name}.svg"), "w").write("\n".join(o))
