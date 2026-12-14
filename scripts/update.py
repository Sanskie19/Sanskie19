"""Build public profile artwork with Python's standard library."""
import datetime as dt
import json
import re
import time
from pathlib import Path
from string import Template
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

USER = 'Sanskie19'
MONTHS = 'Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des'.split()
PALETTE = ['#302f50', '#6253a3', '#9878d5', '#d58ac5', '#ffbc89']
today = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date()
start = today.replace(month=1, day=1)


def fetch(url):
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'Sanskie19-profile'}), timeout=30) as response:
                return response.read().decode()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(4 * (attempt + 1))


def contributions():
    html = fetch(f'https://github.com/users/{USER}/contributions?from={start}&to={today}')
    counts = dict(re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>\s*(No|[\d,]+) contribution', html))
    calendar = {}
    for row in re.findall(r'<td\b[^>]*data-date=[^>]+>', html):
        attr = dict(re.findall(r'([\w-]+)="([^"]*)"', row))
        day = dt.date.fromisoformat(attr['data-date'])
        if start <= day <= today:
            n = counts[attr['id']]
            calendar[day] = (0 if n == 'No' else int(n.replace(',', '')), int(attr['data-level']))
    if len(calendar) != (today - start).days + 1:
        raise ValueError('Incomplete public calendar. Keeping previous images.')
    return sorted(calendar.items())


def stats(days):
    monthly = [0] * 12
    active = run = best = peak = 0
    for date, (count, _) in days:
        monthly[date.month - 1] += count
        active += bool(count)
        run = run + 1 if count else 0
        best = max(best, run)
        peak = max(peak, count)
    bars = []
    for i, count in enumerate(monthly):
        x = 26 + i * 31
        h = round(96 * count / max(1, max(monthly)), 1)
        fill = '#ffbe94' if i == today.month-1 else 'url(#bar)'
        if not count:
            fill = '#585374'
        bars.append(f'<g><title>{MONTHS[i]} · {count}</title><rect x="{x}" y="{153-h:.1f}" width="20" height="{max(h,2)}" rx="3" fill="{fill}"/>')
        if count:
            bars.append(f'<text x="{x+10}" y="{147-h:.1f}" font-size="13" text-anchor="middle">{count}</text>')
        bars.append(f'<text x="{x+10}" y="174" font-size="12" text-anchor="middle" fill="#c2c1dc">{MONTHS[i][0]}</text></g>')
    template = Template(Path('scripts/stats.tpl').read_text(encoding='utf8'))
    return template.substitute(total=sum(monthly), active=active, best=best, peak=peak, bars=''.join(bars))


def snake(days):
    shift = (start.weekday() + 1) % 7
    cells = {divmod(i + shift, 7): row for i, row in enumerate(days)}
    width = max(880, 66 + max(x for x, y in cells)*16)
    path = []
    y = shift
    for x in range(max(x for x, y in cells) + 1):
        path.append((x, y))
        targets = [j for j in range(7) if (x,j) in cells and cells[x,j][1][0]]
        if targets and abs(targets[0]-y) > abs(targets[-1]-y):
            targets.reverse()
        for goal in targets:
            while y != goal:
                y += 1 if goal > y else -1
                path.append((x,y))
    def pos(x, y):
        return f'{52+16*x}px,{46+16*y}px'
    frames = ''.join(f'{88*i/len(path):.3f}%{{transform:translate({pos(*cell)})}}' for i, cell in enumerate(path))
    duration = max(12, len(path)*0.155)
    step = .88*duration/len(path)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="164" viewBox="0 0 {width} 164">',
           f'<style>.crawl{{animation:move {duration:.2f}s linear infinite backwards}}.flash{{opacity:0;animation:feed {duration:.2f}s linear infinite}}',
           '@keyframes feed{0%,3%{opacity:1}8%,100%{opacity:0}}',
           '@keyframes move{'+frames+'0%,90%,100%{opacity:0}1%,87%{opacity:1}}',
           '@media(prefers-reduced-motion:reduce){*{animation:none!important}.crawl{opacity:0}}</style>',
           f'<rect width="{width}" height="164" rx="13" fill="#16162f"/><g fill="#bfbcd9" font-family="Segoe UI,sans-serif" font-size="13">']
    for i, name in enumerate(['Sen','Rab','Jum']):
        out.append(f'<text x="11" y="{66+i*32}">{name}</text>')
    for (x,y), (date,(n,level)) in cells.items():
        month = MONTHS[date.month-1]
        if date.day == 1:
            out.append(f'<text x="{45+x*16}" y="24">{month}</text>')
        out.append(f'<g transform="translate({52+x*16} {46+y*16})"><title>{date.day} {month} · {n} kontribusi</title>')
        tile = '<rect x="-7" y="-7" width="14" height="14" rx="3"'
        out.append(f'{tile} fill="{PALETTE[level]}"/>')
        if n:
            out.append(f'{tile} fill="#89ffe1" class="flash" style="animation-delay:{step*path.index((x,y)):.3f}s"/>')
        out.append('</g>')
    out.append('</g>')
    for i in reversed(range(min(8,len(path)))):
        out.append(f'<g class="crawl" style="animation-delay:{step*i:.3f}s"><rect x="-7" y="-7" width="14" height="14" rx="4" fill="#79ffda" opacity="{1-i*.09:.2f}"/>')
        if not i:
            out.append('<path d="M2-5v3m0 4v3" stroke="#191936" stroke-width="3"/>')
        out.append('</g>')
    return ''.join(out) + '</svg>'


def main():
    days = contributions()
    api = f'https://api.github.com/users/{USER}'
    user = json.loads(fetch(api))
    repos = []
    for page in range(1, user['public_repos']//100 + 2):
        batch = json.loads(fetch(f'{api}/repos?type=owner&per_page=100&page={page}'))
        repos.extend(batch)
        if len(batch) < 100:
            break
    forks = sum(r['fork'] for r in repos)
    label = f"1 Jan – {today.day} {MONTHS[today.month-1]} {today.year} · {len(repos)} repo publik · {forks} fork · {user['followers']} pengikut"
    readme = Path('README.md').read_text(encoding='utf8')
    readme, matches = re.subn(r'^1 Jan – .* pengikut$', label, readme, flags=re.M)
    if matches != 1:
        raise ValueError('Missing summary line')
    readme = re.sub(r'Kalender kontribusi GitHub \d{4}', f'Kalender kontribusi GitHub {today.year}', readme)
    images = {'stats.svg': stats(days), 'snake.svg': snake(days)}
    for image in images.values():
        ET.fromstring(image)
    for name, content in {**images, 'README.md':readme}.items():
        Path(name).write_text(content,encoding='utf8')
    print(label, sum(n for _,(n,_) in days), 'kontribusi')


if __name__ == '__main__':
    main()

