"""Draws the last year of GitHub contributions as a night city with a dragon.

Run by .github/workflows/city.yml. Uses only the Python standard library.
  GITHUB_TOKEN=... python scripts/city.py neeraj477
  python scripts/city.py neeraj477 --data data.json     (offline preview)
"""
import datetime as dt, json, os, pathlib, sys, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from dragon import *

OUT = HERE.parent / "art"
QUERY = """query($u:String!,$m:String!){
  user(login:$u){
    contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}
    repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){nodes{
      languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}
  search(query:$m,type:ISSUE,first:1){issueCount}}"""


def fetch(user):
    body = json.dumps({"query": QUERY, "variables": {"u": user, "m": f"author:{user} is:pr is:merged is:public"}})
    req = urllib.request.Request("https://api.github.com/graphql", body.encode(),
                                 {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
    data = json.load(urllib.request.urlopen(req, timeout=30))
    if data.get("errors"):
        sys.exit(f"GitHub API error: {data['errors']}")
    u, langs = data["data"]["user"], {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    days = [[d["date"], d["contributionCount"]]
            for w in u["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    return {"days": days, "languages": langs, "merged": data["data"]["search"]["issueCount"]}


def streak(counts):
    """Current streak. A day without contributions yet today does not break it."""
    c = counts[:-1] if counts and counts[-1] == 0 else counts
    n = 0
    for x in reversed(c):
        if not x: break
        n += 1
    return n


def city(data, W, H, weeks, sx, sy, ox, oy, loop_pts, front_y, mobile, name):
    all_counts = [c for _, c in data["days"]]
    first = dt.date.fromisoformat(data["days"][0][0])
    lead = (first.weekday() + 1) % 7                      # Sunday is row 0
    cells = [((i + lead) // 7, (i + lead) % 7, dt.date.fromisoformat(d), c) for i, (d, c) in enumerate(data["days"])]
    skip = max(0, cells[-1][0] + 1 - weeks)
    cells = [(w - skip, r, d, c) for w, r, d, c in cells if w >= skip]
    top = max(max(c for *_, c in cells), 1)
    iso = lambda w, r: (ox + (w - r) * sx, oy + (w + r) * sy)
    g = .1                                                # gap between plots
    floor, towers, months, seen = "", "", "", None
    for w, r, d, c in sorted(cells, key=lambda q: (q[0] + q[1], q[0])):
        A, B, C, D = iso(w + g, r + g), iso(w + 1 - g, r + g), iso(w + 1 - g, r + 1 - g), iso(w + g, r + 1 - g)
        floor += "M" + "L".join("%.1f %.1f" % p for p in (A, B, C, D)) + "Z"
        if d.day == 1:                                    # the week a month starts in, the current one included
            x, y = iso(w, 7.9)
            new_year = d.month == 1 and x > 80
            x = max(x, 36)                                # keep the first label inside the card
            months += (f'<text class="m" x="{x:.0f}" y="{y+8:.0f}" text-anchor="end"'
                       + (f' fill="{GOLD}">{d:%b %Y}' if new_year else f'>{d:%b}') + '</text>')
        if not c: continue
        t = (c / top) ** .5
        h = 10 + (H * .27) * t
        col = ramp(.08 + .92 * t)
        up = lambda p: "%.1f %.1f" % (p[0], p[1] - h)
        at = lambda p: "%.1f %.1f" % p
        s = (f'<path d="M{at(D)}L{at(C)}L{up(C)}L{up(D)}Z" fill="{mix(col, INK, .62)}"/>'
             f'<path d="M{at(C)}L{at(B)}L{up(B)}L{up(C)}Z" fill="{mix(col, INK, .4)}"/>'
             f'<path d="M{up(A)}L{up(B)}L{up(C)}L{up(D)}Z" fill="{mix(col, "#ffffff", .2)}"/>')
        win = ""
        for k in range(int((h - 6) // 9)):                # lit windows
            for j in (0, 1):
                f = .24 + j * .36
                if (w * 7 + r * 3 + k * 5 + j * 2) % 4:
                    for P, Q in ((D, C), (C, B)):
                        x = P[0] + (Q[0] - P[0]) * f; y = P[1] + (Q[1] - P[1]) * f - h + 7 + k * 9
                        dx = (Q[0] - P[0]) * .2; dy = (Q[1] - P[1]) * .2
                        win += f"M{x:.1f} {y:.1f}l{dx:.1f} {dy:.1f}v3.4l{-dx:.1f} {-dy:.1f}Z"
        if win: s += f'<path d="{win}" fill="{GOLD}" opacity=".85"/>'
        label = f"{c} contribution{'s' * (c != 1)} on {d.day} {d:%B %Y}"
        towers += f'<g class="tw" style="animation-delay:{(w / weeks) * 1.1:.2f}s"><title>{label}</title>{s}</g>'
    defs, body = dragon(loop_pts, speed=84, size=.95, segs=34, uid="d", start=.05)
    stars = "".join(f'<circle cx="{(i * 197 + 31) % W}" cy="{(150 if mobile else 92) + (i * 83 + 17) % int(H * .5)}" r="{(.7, 1, 1.3)[i % 3]}"/>' for i in range(W // 12))

    best = max(range(len(all_counts)), key=lambda i: all_counts[i])
    stats = [(sum(all_counts), "contributions in a year"), (data["merged"], "merged pull requests"),
             (streak(all_counts), "day streak"), (all_counts[best], "on the busiest day")]
    st, big, small = "", (30 if not mobile else 32), (13 if not mobile else 14)
    for i, (n, lab) in enumerate(stats):
        x, y = (30 + i * (W - 40) / 4, 54) if not mobile else (24 + (i % 2) * W * .47, 52 + (i // 2) * 66)
        st += f'<text class="d" x="{x:.0f}" y="{y}" font-size="{big}" fill="{ramp(i / 3)}">{n:,}</text><text class="s" x="{x:.0f}" y="{y + 21}" font-size="{small}" fill="#b9c4d8">{lab}</text>'
    langs = sorted(((k, v) for k, v in data["languages"].items() if k != "Jupyter Notebook"), key=lambda q: -q[1])[:4 if mobile else 5]
    total = sum(v for _, v in langs) or 1
    bw = W - 48 if mobile else 396
    bx, by, lg = 24 if mobile else 30, H - (74 if mobile else 88), ""
    bars = ""
    x = bx
    for i, (k, v) in enumerate(langs):
        seg = bw * v / total; col = ramp(i / max(1, len(langs) - 1))
        bars += f'<rect x="{x:.1f}" y="{by}" width="{seg:.1f}" height="9" fill="{col}"/>'; x += seg
        cx, cy = bx + (i % (2 if mobile else 3)) * (bw / (2 if mobile else 3)), by + 31 + (i // (2 if mobile else 3)) * 21
        lg += f'<circle cx="{cx + 4:.0f}" cy="{cy - 4}" r="4" fill="{col}"/><text class="s" x="{cx + 14:.0f}" y="{cy}" font-size="{13 if not mobile else 14}" fill="#b9c4d8">{k} {100 * v / total:.0f}%</text>'
    span = f"{cells[0][2].day} {cells[0][2]:%b %Y} to {cells[-1][2].day} {cells[-1][2]:%b %Y}"
    lg += f'<text class="m" x="{W - 26}" y="{by - 16 if mobile else H - 24}" font-size="{13 if mobile else 12}" text-anchor="end" fill="{MUTED}">{span}</text>'
    alt = f"City of contributions: {stats[0][0]} in the last year, {stats[1][0]} merged pull requests, {stats[2][0]} day streak"
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{alt}"><style>{font_css("dms")}
.tw{{transform-box:fill-box;transform-origin:50% 100%;animation:up .9s cubic-bezier(.2,.9,.3,1.15) backwards}}@keyframes up{{from{{transform:scaleY(.02)}}}}@media(prefers-reduced-motion:reduce){{.tw{{animation:none}}}}</style>
<defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="{INK}"/><stop offset="1" stop-color="#171b3b"/></linearGradient><radialGradient id="glow"><stop stop-color="{MAGENTA}" stop-opacity=".34"/><stop offset=".5" stop-color="{VIOLET}" stop-opacity=".16"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient>
<clipPath id="card"><rect width="{W}" height="{H}" rx="18"/></clipPath><clipPath id="front"><rect y="{front_y}" width="{W}" height="{H}"/></clipPath><clipPath id="bar"><rect x="{bx}" y="{by}" width="{bw}" height="9" rx="4.5"/></clipPath>{defs}</defs>
<g clip-path="url(#card)"><rect width="{W}" height="{H}" fill="url(#sky)"/><g fill="#cfd8ff" opacity=".55">{stars}</g><ellipse cx="{W * .86:.0f}" cy="{H * .6:.0f}" rx="{W * .42:.0f}" ry="{H * .5:.0f}" fill="url(#glow)"/>
<path d="{floor}" fill="#1c2546"/><g font-size="{11.5 if not mobile else 13}" fill="{MUTED}">{months}</g>
{body}{towers}<g clip-path="url(#front)">{body}</g>{st}<g clip-path="url(#bar)">{bars}</g>{lg}</g><rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="17.5" fill="none" stroke="{LINE}"/></svg>'''
    (OUT / name).write_text(svg)
    print(name, len(svg))


if __name__ == "__main__":
    user = sys.argv[1]
    data = json.loads(pathlib.Path(sys.argv[3]).read_text()) if "--data" in sys.argv else fetch(user)
    city(data, 880, 540, 53, 13.6, 5.7, 122, 128,
         [(800, 330), (690, 250), (560, 175), (420, 130), (290, 140), (180, 200), (250, 285), (400, 330), (560, 420), (700, 490), (820, 480), (850, 400)],
         395, False, "city.svg")
    city(data, 480, 620, 24, 14.2, 7.0, 122, 238,
         [(420, 350), (330, 260), (210, 205), (90, 240), (70, 330), (180, 390), (290, 470), (400, 500), (455, 430)],
         425, True, "city-mobile.svg")
