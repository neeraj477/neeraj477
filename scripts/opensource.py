"""Draws the Open source section: one animated row per project with merged pull requests.

Run by .github/workflows/city.yml. Uses only the Python standard library.
  GITHUB_TOKEN=... python scripts/opensource.py neeraj477
Writes art/oss/*.svg and the part of README.md between the oss:start and oss:end markers.
"""
import base64, collections, html, json, os, pathlib, re, sys, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from dragon import *

ROOT = HERE.parent
OUT = ROOT / "art" / "oss"
MAX_ROWS = 14
FILES = {"d": "oss-display", "s": "oss-sans", "m": "oss-mono"}
SANS = [int(x) for x in "20 36 47 93 63 90 67 26 45 45 46 57 30 42 30 43 66 44 60 58 61 59 62 53 61 62 34 34 64 75 64 55 91 67 63 74 70 58 52 73 72 28 50 65 53 86 72 75 64 75 66 66 61 72 64 98 66 61 66 42 43 42 68 66 54 58 62 58 62 60 38 62 63 28 29 54 28 90 63 62 62 62 40 54 43 63 55 80 55 56 53 45 30 45 72".split()]                  # Manrope Bold widths, ASCII 32-126, per 100 px
QUERY = """query($q:String!,$after:String){search(query:$q,type:ISSUE,first:100,after:$after){
  pageInfo{hasNextPage endCursor}
  nodes{... on PullRequest{number title url mergedAt repository{nameWithOwner name stargazerCount owner{login avatarUrl(size:72)}}}}}}"""


def search(q):
    nodes, after = [], None
    while True:
        req = urllib.request.Request("https://api.github.com/graphql",
                                     json.dumps({"query": QUERY, "variables": {"q": q, "after": after}}).encode(),
                                     {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
        data = json.load(urllib.request.urlopen(req, timeout=30))
        if data.get("errors"):
            sys.exit(f"GitHub API error: {data['errors']}")
        page = data["data"]["search"]
        nodes += [n for n in page["nodes"] if n]
        if not page["pageInfo"]["hasNextPage"]:
            return nodes
        after = page["pageInfo"]["endCursor"]


def group(prs):
    """Pull requests by project. Most merged first, then the better known project."""
    by = collections.defaultdict(list)
    for p in prs:
        by[p["repository"]["nameWithOwner"]].append(p)
    return sorted(by.values(), key=lambda v: (-len(v), -v[0]["repository"]["stargazerCount"]))


def avatar(url):
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return f"data:{r.headers.get_content_type()};base64,{base64.b64encode(r.read()).decode()}"
    except OSError:
        return None                                       # the row falls back to a letter


esc = html.escape
load = lambda k: (HERE / "fonts" / f"{FILES[k]}.woff2").read_bytes()
sans_w = lambda s, size: sum(SANS[ord(c) - 32] if 32 <= ord(c) < 127 else 60 for c in s) * size / 100
mono_w = lambda s, size: len(s) * size * .6


def cut(s, chars):
    return s if len(s) <= chars else s[:max(1, chars - 1)].rstrip() + "…"


def frame(W, H, col, i, label, body, fonts="dsm", defs="", strong=False):
    """Rounded card with a colored wash on the right and a light that runs around the border."""
    per = 2 * (W + H) - 60
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label, True)}"><style>{font_css(fonts, load)}
.run{{stroke-dasharray:90 {per - 90};animation:run 9s linear {-i * .62:.2f}s infinite}}.tail{{stroke-dasharray:190 {per - 190};animation:run 9s linear {-i * .62 - .0:.2f}s infinite;opacity:.35}}@keyframes run{{from{{stroke-dashoffset:{per}}}to{{stroke-dashoffset:0}}}}@media(prefers-reduced-motion:reduce){{.run,.tail{{animation:none;opacity:0}}}}</style>
<defs><linearGradient id="w"><stop stop-color="{col}" stop-opacity="{.30 if strong else .04}"/><stop offset=".55" stop-color="{col}" stop-opacity="{.05 if strong else .03}"/><stop offset="1" stop-color="{col}" stop-opacity="{.10 if strong else .20}"/></linearGradient><clipPath id="c"><rect width="{W}" height="{H}" rx="15"/></clipPath>{defs}</defs>
<rect width="{W}" height="{H}" rx="15" fill="{PANEL}"/><rect width="{W}" height="{H}" rx="15" fill="url(#w)"/><g clip-path="url(#c)">{body}</g>
<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="14.25" fill="none" stroke="{mix(LINE, col, .22)}" stroke-width="1.5"/>
<g fill="none" stroke-width="1.8" stroke-linecap="round"><rect class="tail" x=".9" y=".9" width="{W - 1.8}" height="{H - 1.8}" rx="14.1" pathLength="{per}" stroke="{col}"/><rect class="run" x=".9" y=".9" width="{W - 1.8}" height="{H - 1.8}" rx="14.1" pathLength="{per}" stroke="{mix(col, '#ffffff', .55)}"/></g></svg>'''


def arrow(x, y, col):
    return f'<path d="M{x} {y + 5}l10 -10m-7.5 0h7.5v7.5" fill="none" stroke="{col}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'


def logo(x, y, s, data, login, col):
    clip = f'<clipPath id="l"><rect x="{x}" y="{y}" width="{s}" height="{s}" rx="7"/></clipPath>'
    if data:
        return f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="7" fill="#fff"/><image href="{data}" x="{x}" y="{y}" width="{s}" height="{s}" clip-path="url(#l)"/>', clip
    return f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="7" fill="{col}"/><text class="s" x="{x + s / 2}" y="{y + s * .7:.1f}" font-size="{s * .6:.0f}" text-anchor="middle" fill="{INK}">{esc(login[0].upper())}</text>', clip


def row(prs, i, n, img, mobile):
    repo, last = prs[0]["repository"], max(prs, key=lambda p: p["mergedAt"])
    col = ramp(i / max(1, n - 1)); hi = mix(col, "#ffffff", .22)
    org, name, count = repo["owner"]["login"], repo["name"], len(prs)
    W, H = (480, 92) if mobile else (880, 58)
    s = 34 if mobile else 30
    pic, clip = logo(18, 15 if mobile else 14, s, img, org, col)
    x, ty, fs, ms = (64, 38, 17, 14.5) if mobile else (62, 35, 16, 13.5)
    limit = (376 if mobile else 372) - x                  # room for "org / repo"
    org = cut(org, 22)
    rest = limit - sans_w(org, fs) - ms * 1.8
    title = (f'<text x="{x}" y="{ty}"><tspan class="s" font-size="{fs}" fill="{TEXT}">{esc(org)}</tspan>'
             f'<tspan class="m" font-size="{ms}" fill="#5d6b86" dx="{ms * .55:.1f}">/</tspan><tspan class="m" font-size="{ms}" fill="{MUTED}" dx="{ms * .55:.1f}">{esc(cut(name, int(rest / (ms * .6))))}</tspan></text>')
    num, ps = f"#{last['number']}", 14 if mobile else 12.5
    px, py = (64, 68) if mobile else (392, 34)
    tx = px + mono_w(num, ps) + 11
    room = (W - 20 - tx) if mobile else (716 - tx)
    pr = (f'<text class="m" y="{py}" font-size="{ps}"><tspan x="{px}" fill="{hi}">{num}</tspan>'
          f'<tspan x="{tx:.1f}" fill="#c3cde0">{esc(cut(last["title"], int(room / (ps * .6))))}</tspan></text>')
    if mobile:
        end = f'<text class="d" x="436" y="40" font-size="22" text-anchor="end" fill="{hi}">{count}</text>{arrow(448, 32, hi)}'
    else:
        end = (f'<text class="d" x="766" y="37.5" font-size="22" text-anchor="end" fill="{hi}">{count}</text>'
               f'<text class="m" x="778" y="35" font-size="12" fill="{MUTED}">merged</text>{arrow(845, 29, hi)}')
    label = f"{repo['nameWithOwner']}: {count} merged pull request{'s' * (count != 1)}, latest {num} {last['title']}"
    return frame(W, H, col, i, label, pic + title + pr + end, defs=clip)


def header(merged, review, repos, mobile):
    W, H = (480, 96) if mobile else (880, 70)
    stats = f"{merged} merged · {review} in review · {repos} repos"
    if mobile:
        loop_pts = [(300, 34), (360, 20), (420, 34), (455, 52), (420, 66), (360, 50), (300, 56), (265, 46)]
    else:
        loop_pts = [(330, 44), (400, 20), (470, 42), (540, 24), (590, 36), (545, 54), (470, 26), (400, 52), (330, 24), (290, 34)]
    defs, body = dragon(loop_pts, speed=62, size=.52, segs=26, uid="h", start=.1)
    text = (f'<text class="d" x="24" y="{43 if mobile else 44}" font-size="{24 if mobile else 23}" fill="{TEXT}">Open source</text>'
            + (f'<text class="m" x="24" y="74" font-size="14.5" fill="#b9c4d8">{stats}</text>' if mobile else
               f'<text class="m" x="856" y="40" font-size="13" text-anchor="end" fill="#b9c4d8">{stats}</text>'))
    grad = f'<linearGradient id="u"><stop stop-color="{TEAL}"/><stop offset=".5" stop-color="{VIOLET}"/><stop offset="1" stop-color="{MAGENTA}"/></linearGradient>'
    bar = f'<rect y="{H - 2.5}" width="{W}" height="2.5" fill="url(#u)"/>'
    return frame(W, H, TEAL, 0, f"Open source: {stats}", body + text + bar, defs=defs + grad, strong=True)


def review_row(groups, total, i, mobile):
    W, H = (480, 92) if mobile else (880, 58)
    col, hi = MAGENTA, mix(MAGENTA, "#ffffff", .3)
    lead = f"{total} more in review"
    y = 37 if mobile else 35
    body = (f'<circle cx="33" cy="{y - 6}" r="11" fill="{col}" opacity=".25"><animate attributeName="r" values="8;13;8" dur="2.6s" repeatCount="indefinite"/></circle><circle cx="33" cy="{y - 6}" r="4.5" fill="{hi}"/>'
            f'<text class="s" x="{64 if mobile else 56}" y="{y}" font-size="{17 if mobile else 16}" fill="{TEXT}">{lead}</text>{arrow(448 if mobile else 845, y - 6, hi)}')
    x = 18 if mobile else 56 + sans_w(lead, 16) + 22
    fs, cy, stop = (12, 66, 462) if mobile else (11.5, 29, 822)
    shown = 0
    for k, g in enumerate(groups):
        name = g[0]["repository"]["nameWithOwner"]
        w = mono_w(name, fs) + 20
        left = len(groups) - k - 1
        if x + w + (62 if left else 0) > stop: break
        body += (f'<rect x="{x:.1f}" y="{cy - 13}" width="{w:.1f}" height="26" rx="13" fill="{INK}" stroke="{mix(LINE, col, .25)}"/>'
                 f'<text class="m" x="{x + 10:.1f}" y="{cy + 4}" font-size="{fs}" fill="#c3cde0">{esc(name)}</text>')
        x += w + 7; shown += 1
    if len(groups) > shown:
        body += f'<text class="m" x="{x + 3:.1f}" y="{cy + 4}" font-size="{fs}" fill="{MUTED}">+{len(groups) - shown} more</text>'
    return frame(W, H, col, i, f"{lead}, in {len(groups)} projects", body)


def main(user, merged, opened, get_avatar=avatar):
    if not merged:
        sys.exit("No merged pull requests came back, so nothing was changed.")
    groups, waiting = group(merged), sorted(group(opened), key=lambda v: -v[0]["repository"]["stargazerCount"])
    OUT.mkdir(parents=True, exist_ok=True)
    made, md = set(), []

    def add(slug, alt, href, draw):
        for mobile in (False, True):
            f = f"{slug}{'-mobile' * mobile}.svg"
            (OUT / f).write_text(draw(mobile)); made.add(f)
        md.append(f'  <a href="{esc(href)}"><picture><source media="(max-width: 600px)" srcset="./art/oss/{slug}-mobile.svg">'
                  f'<img src="./art/oss/{slug}.svg" width="100%" alt="{esc(alt, True)}"></picture></a>')

    pulls = lambda q: "https://github.com/search?type=pullrequests&q=" + urllib.parse.quote_plus(f"is:pr author:{user} {q}")
    rows = groups[:MAX_ROWS]
    add("0-header", f"Open source: {len(merged)} merged, {len(opened)} in review, {len(groups)} repos", pulls("is:merged"),
        lambda m: header(len(merged), len(opened), len(groups), m))
    for i, g in enumerate(rows):
        r = g[0]["repository"]; img = get_avatar(r["owner"]["avatarUrl"])
        add(re.sub(r"[^a-z0-9]+", "-", r["nameWithOwner"].lower()).strip("-"),
            f"{r['nameWithOwner']}: {len(g)} merged pull request{'s' * (len(g) != 1)}",
            f"https://github.com/{r['nameWithOwner']}/pulls?q=" + urllib.parse.quote_plus(f"is:pr author:{user} is:merged"),
            lambda m: row(g, i, len(rows), img, m))
    if opened:
        add("9-review", f"{len(opened)} more pull requests in review", pulls("is:open"),
            lambda m: review_row(waiting, len(opened), len(rows) + 1, m))
    for f in OUT.glob("*.svg"):
        if f.name not in made: f.unlink()

    items = []
    for g in groups:
        items += [f"- **{p['repository']['nameWithOwner']}** [#{p['number']}]({p['url']}) "
                  + re.sub(r"([\\`*_\[\]<>|~@#])", r"\\\1", p["title"]) for p in sorted(g, key=lambda p: p["mergedAt"], reverse=True)]
    block = ("<!-- oss:start (rewritten nightly by scripts/opensource.py) -->\n<p align=\"center\">\n" + "\n".join(md) + "\n</p>\n\n"
             f"<details>\n<summary>All {len(merged)} merged pull requests</summary>\n\n" + "\n".join(items) + "\n\n</details>\n<!-- oss:end -->")
    readme = ROOT / "README.md"
    text = readme.read_text()
    new, n = re.subn(r"<!-- oss:start.*?<!-- oss:end -->", lambda _: block, text, flags=re.S)
    if n != 1: sys.exit("README.md needs exactly one oss:start/oss:end block.")
    if new != text: readme.write_text(new)
    print(f"{len(merged)} merged in {len(groups)} repos, {len(opened)} in review")


if __name__ == "__main__":
    user = sys.argv[1]
    main(user, search(f"author:{user} is:pr is:merged is:public"), search(f"author:{user} is:pr is:open draft:false is:public"))
