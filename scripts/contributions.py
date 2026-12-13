"""Turn GitHub's public contribution calendar into a self-contained SVG."""

from collections import defaultdict
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
import sys
from time import sleep
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag != 'td' or 'data-date' not in data or 'data-level' not in data:
            return
        day = date.fromisoformat(data['data-date'])
        level = int(data['data-level'])
        if day in self.days or level not in range(5):
            raise ValueError('Unexpected calendar cell')
        self.days[day] = level


def fetch_days():
    request = Request('https://github.com/users/xxvcc/contributions', headers={
        'User-Agent': 'xxvcc-profile-calendar', 'Accept': 'text/html'})
    for attempt in range(3):
        try:
            parser = Calendar()
            with urlopen(request, timeout=20) as response:
                parser.feed(response.read().decode('utf-8'))
            parser.close()
            days = parser.days
            if not (364 <= len(days) <= 371 and (max(days) - min(days)).days == len(days) - 1):
                raise ValueError('Incomplete calendar. Keep the last good image.')
            return days
        except (OSError, ValueError):
            if attempt == 2:
                raise
            sleep(3 * (attempt + 1))


def grid(days):
    start = min(days)
    sunday = start - timedelta(days=(start.weekday() + 1) % 7)
    return {divmod((day - sunday).days, 7): days[day] for day in sorted(days)}


def route(cells):
    """Visit the two extreme active rows per week. Each move is one grid step."""
    weeks = defaultdict(list)
    for (x, y), level in cells.items():
        if level:
            weeks[x].append(y)
    # Pick the direction of each vertical run to minimize travel between weeks.
    choices = {y: (abs(3 - y) * 0.01, [(-1, y)]) for y in range(7)}
    for x in range(max(cells)[0] + 1):
        lo, hi = min(weeks[x], default=6), max(weeks[x], default=0)
        candidates = defaultdict(list)
        for y, (cost, turns) in choices.items():
            for end in range(7):
                if min(y, end) <= lo and max(y, end) >= hi:
                    candidates[end].append((cost + abs(y - end), turns + [(x, end)]))
        choices = {end: min(options) for end, options in candidates.items()}
    _, turns = min(choices.values())
    path = turns[:1]
    for x, end in turns[1:]:
        px, y = path[-1]
        path.extend((i, y) for i in range(px + 1, x + 1))
        step = 1 if end > y else -1
        path.extend((x, row) for row in range(y + step, end + step, step))
    x, y = path[-1]
    path.extend((i, y) for i in range(x + 1, max(cells)[0] + 14))
    if not {p for p, v in cells.items() if v}.issubset(path):
        raise ValueError('Unvisited contribution')
    return path


def svg(cells):
    path = route(cells)
    hits = {p: index for index, p in enumerate(path) if cells.get(p)}
    width = (max(cells)[0] + 1) * 20
    tick = 0.115
    steps = len(path) + 16
    duration = steps * tick
    colors = ['#888ba3', '#a79af7', '#8265eb', '#5951db', '#4880f5']
    tail = ['#8364eb', '#9363f1', '#a560f4', '#be5cee', '#d959e4',
            '#ef57cd', '#fc63b0', '#ff7392', '#ff886f', '#ffad55']
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="140" viewBox="0 0 {width} 140" role="img">',
             '<title>XXV.CC · 过去一年的 GitHub 贡献轨迹</title>', '<style>',
             '.empty{fill:#888ba3;fill-opacity:.17}',
             f'.snake{{animation:walk {duration:.3f}s linear infinite both}}',
             '@keyframes walk{']
    for index, (x, y) in enumerate(path):
        if 0 < index < len(path) - 1:
            before, after = path[index-1], path[index+1]
            if before[0] == after[0] or before[1] == after[1]:
                continue
        lines.append(f'{index * 100 / steps:.5f}%{{transform:translate({x*20+10}px,{y*20+10}px)}}')
    lines.extend([f'100%{{transform:translate({path[-1][0]*20+10}px,{path[-1][1]*20+10}px)}}', '}'])
    for index in hits.values():
        at = 100 * index / steps
        lines.append(f'@keyframes bite{index}{{0%,{at-50/steps:.5f}%{{opacity:1}}{at:.5f}%,94%{{opacity:0}}99%,100%{{opacity:1}}}}')
    lines.extend(['@media(prefers-reduced-motion:reduce){.snake{display:none}.food{animation:none!important}}',
                  '</style>', '<defs><rect id="cell" width="15" height="15" x="2.5" y="2.5" rx="4"/></defs>'])
    for (x, y), level in cells.items():
        pos = f'href="#cell" x="{x*20}" y="{y*20}"'
        lines.append(f'<use {pos} class="empty"/>')
        if level:
            index = hits[x, y]
            lines.append(f'<use {pos} class="food" fill="{colors[level]}" style="animation:bite{index} {duration:.3f}s linear infinite"/>')
    for i, color in enumerate(tail):
        size = 9 + i
        delay = (len(tail) - 1 - i) * tick
        lines.append(f'<g class="snake" style="animation-delay:{delay:.3f}s">')
        lines.append(f'<rect x="{-size/2}" y="{-size/2}" width="{size}" height="{size}" rx="{size/2.5}" fill="{color}"/>')
        if i == len(tail) - 1:
            lines.extend(['<circle cx="3" cy="-3.5" r="1.8" fill="#251844"/>',
                          '<circle cx="3" cy="3.5" r="1.8" fill="#251844"/>'])
        lines.append('</g>')
    lines.append('</svg>')
    result = '\n'.join(lines) + '\n'
    ET.fromstring(result)
    return result


if __name__ == '__main__':
    cells = grid(fetch_days())
    image = svg(cells)
    Path(sys.argv[1]).write_text(image, encoding='utf-8')
    print(f'{len(cells)} days, {sum(bool(v) for v in cells.values())} active, {len(route(cells))} positions')
