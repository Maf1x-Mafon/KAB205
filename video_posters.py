"""Lesson posters built from the portal's existing card artwork."""
import base64
import html
import textwrap
from functools import lru_cache
import card_design


@lru_cache(maxsize=128)
def poster(title):
    art = card_design.generated_cover(title)
    svg = base64.b64decode(art['image'].split(',', 1)[1]).decode()
    lines = textwrap.wrap(title, width=36)[:3]
    top = 560 - len(lines) * 47
    panel = f'<rect x="32" y="{top-22}" width="960" height="{len(lines)*47+44}" rx="16" fill="#12100e" fill-opacity=".92"/>'
    for index, line in enumerate(lines):
        panel += f'<text x="58" y="{top+index*47+26}" fill="#fff3d6" font-family="Arial,sans-serif" font-size="35" font-weight="600">{html.escape(line)}</text>'
    svg = svg.replace('</svg>', panel + '</svg>')
    return 'data:image/svg+xml;base64,' + base64.b64encode(svg.encode()).decode()
