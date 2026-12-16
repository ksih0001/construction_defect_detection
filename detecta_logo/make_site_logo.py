"""Detecta logo (team-chosen design) redrawn as clean vectors in the website's colours.

Viewfinder brackets around a building whose facade is split by vertical slits and a
central crack. Wordmark "Detecta" in Futura Medium, converted to outlines.
Writes SVGs into backend/web/ and this folder, plus PNGs via headless Chrome.
"""
import re
import subprocess
from pathlib import Path
from fontTools.ttLib import TTCollection
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

HERE = Path(__file__).parent
WEB = HERE.parent / 'backend' / 'web'
FUTURA = TTCollection('/System/Library/Fonts/Supplemental/Futura.ttc').fonts[0]  # Medium
TEAL, INK, WHITE = '#006f69', '#162f41', '#ffffff'
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'


def text(s, size, x, y, tracking=0.0, font=FUTURA):
    cmap, gs = font.getBestCmap(), font.getGlyphSet()
    scale = size / font['head'].unitsPerEm
    pen, cx = SVGPathPen(gs), x
    for ch in s:
        g = gs[cmap[ord(ch)]]
        g.draw(TransformPen(pen, (scale, 0, 0, -scale, cx, y)))
        cx += g.width * scale + tracking
    return pen.getCommands(), cx - tracking


def svg(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" '
            f'width="{w:g}" height="{h:g}">{body}</svg>')


def mark(color, x=0, y=0, uid='d'):
    """160x160 icon: brackets + building with slits and a central crack."""
    P = lambda px, py: f'{px + x:g} {py + y:g}'
    a, t = 34, 8
    frame = (f'<g fill="none" stroke="{color}" stroke-width="{t}" stroke-linecap="butt" '
             f'stroke-linejoin="miter">'
             f'<path d="M{P(14, 14 + a)} V{14 + y} H{14 + a + x}"/>'
             f'<path d="M{P(146 - a, 14)} H{146 + x} V{14 + a + y}"/>'
             f'<path d="M{P(146, 146 - a)} V{146 + y} H{146 - a + x}"/>'
             f'<path d="M{P(14 + a, 146)} H{14 + x} V{146 - a + y}"/></g>')
    building = f'M{P(46, 126)} V{66 + y} L{P(80, 32)} L{P(114, 66)} V{126 + y} Z'
    cuts = ''.join(f'<rect x="{cx + x:g}" y="{y:g}" width="4.5" height="160" fill="black"/>'
                   for cx in (56, 66.5, 89, 99.5))
    crack = f'{P(80, 28)} {P(78.5, 58)} {P(81.5, 74)} {P(79, 96)} {P(80.5, 130)}'
    return (f'<defs><mask id="{uid}" maskUnits="userSpaceOnUse">'
            f'<rect x="{x:g}" y="{y:g}" width="160" height="160" fill="white"/>{cuts}'
            f'<polyline points="{crack}" fill="none" stroke="black" stroke-width="6" '
            f'stroke-linejoin="miter"/></mask></defs>'
            + frame + f'<path d="{building}" fill="{color}" mask="url(#{uid})"/>')


def lockup(icon_color, word_color, uid):
    word, end = text('Detecta', 104, 192, 121, tracking=1)
    return svg(round(end + 8), 160, mark(icon_color, 0, 0, uid) +
               f'<path d="{word}" fill="{word_color}"/>')


outputs = {
    'detecta.svg': lockup(TEAL, INK, 'a'),
    'detecta-white.svg': lockup(WHITE, WHITE, 'b'),
    'detecta-mark.svg': svg(160, 160, mark(TEAL, 0, 0, 'c')),
    'detecta-mark-white.svg': svg(160, 160, mark(WHITE, 0, 0, 'e')),
}
for name, content in outputs.items():
    (HERE / name).write_text(content)
for name in ('detecta.svg', 'detecta-mark.svg'):
    (WEB / name).write_text(outputs[name])

for name in outputs:
    w, h = re.search(r'viewBox="0 0 (\S+) (\S+)"', outputs[name]).groups()
    subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars',
                    '--default-background-color=00000000', '--force-device-scale-factor=4',
                    f'--window-size={w},{h}', f'--screenshot={HERE / name.replace(".svg", ".png")}',
                    f'file://{HERE / name}'], capture_output=True, check=False)
print('ok')
