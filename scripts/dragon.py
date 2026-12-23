"""Shared drawing helpers: palette, embedded fonts and the dragon."""
import base64, math, pathlib

HERE = pathlib.Path(__file__).parent
INK, PANEL, LINE = "#080c16", "#0d1220", "#1f2940"
TEXT, MUTED = "#eaf0fb", "#93a1b8"
TEAL, VIOLET, MAGENTA, GOLD = "#19d3c5", "#8b5cf6", "#e233c4", "#ffd166"
FONTS = {"d": ("Unbounded", 800, "unbounded-800"), "m": ("JBMono", 500, "jetbrains-mono-500"),
         "b": ("JBMono", 700, "jetbrains-mono-700"), "s": ("Manrope", 600, "manrope-600")}
FALLBACK = {"d": "Arial Black,sans-serif", "m": "monospace", "b": "monospace", "s": "sans-serif"}


def font_css(keys, load=None):
    """@font-face rules plus one class per font key (.d display, .m/.b mono, .s sans)."""
    out = ""
    for k in keys:
        fam, wt, file = FONTS[k]
        raw = load(k) if load else (HERE / "fonts" / f"{file}.woff2").read_bytes()
        out += (f"@font-face{{font-family:{fam};font-weight:{wt};src:url(data:font/woff2;base64,"
                f"{base64.b64encode(raw).decode()})}}.{k}{{font-family:{fam},{FALLBACK[k]};font-weight:{wt}}}")
    return out


def mix(a, b, t):
    pa, pb = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(pa, pb))


def ramp(t):
    """Teal to violet to magenta."""
    return mix(TEAL, VIOLET, t * 2) if t < .5 else mix(VIOLET, MAGENTA, t * 2 - 1)


def loop(points):
    """Closed smooth curve through the points. Returns (path data, length)."""
    n, d, length = len(points), "", 0
    d = "M%.1f %.1f" % points[0]
    for i in range(n):
        p0, p1, p2, p3 = (points[(i + k) % n] for k in (-1, 0, 1, 2))
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += "C%.1f %.1f %.1f %.1f %.1f %.1f" % (*c1, *c2, *p2)
        prev = p1
        for s in range(1, 41):
            t = s / 40; u = 1 - t
            q = tuple(u**3 * p1[a] + 3 * u * u * t * c1[a] + 3 * u * t * t * c2[a] + t**3 * p2[a] for a in (0, 1))
            length += math.dist(prev, q); prev = q
    return d, length


def dragon(points, speed=95, size=1.0, segs=34, uid="dg", start=0.0):
    """A dragon seen from above that follows a closed loop. Returns (defs, body)."""
    d, length = loop(points)
    dur = length / speed
    gap = 8.6 * size
    defs = f'<path id="{uid}p" d="{d}"/>'
    parts = []

    def ride(shape, i):
        begin = -(dur * (1 - start)) + i * gap / speed
        begin = begin - dur if begin > 0 else begin
        return (f'<g>{shape}<animateMotion dur="{dur:.2f}s" begin="{begin:.2f}s" repeatCount="indefinite" '
                f'rotate="auto"><mpath href="#{uid}p"/></animateMotion></g>')

    for i in range(segs, 0, -1):
        t = i / segs
        w = (8.6 * (1 - t) ** .55 + 1.5) * size * (.78 if i < 3 else 1)
        c = ramp(t); dark = mix(c, INK, .45)
        s = ""
        if i == segs:  # tail flame
            z = size
            s += (f'<path d="M{4*z:.1f} 0Q{-6*z:.1f} {-9*z:.1f} {-20*z:.1f} {-7*z:.1f}Q{-12*z:.1f} {-3*z:.1f} {-27*z:.1f} 0'
                  f'Q{-12*z:.1f} {3*z:.1f} {-20*z:.1f} {7*z:.1f}Q{-6*z:.1f} {9*z:.1f} {4*z:.1f} 0Z" fill="{GOLD}"/>')
        if i in (8, 20):  # legs
            for m in (-1, 1):
                a, b = 10 * size, 19 * size
                s += (f'<path d="M0 {m*w*.6:.1f}Q{-a:.1f} {m*a*1.1:.1f} {a*.3:.1f} {m*b:.1f}l{5*size:.1f} {m*1.5*size:.1f}'
                      f'M{a*.3:.1f} {m*b:.1f}l{3*size:.1f} {m*5*size:.1f}M{a*.3:.1f} {m*b:.1f}l{-2.5*size:.1f} {m*4.5*size:.1f}" '
                      f'fill="none" stroke="{c}" stroke-width="{2.6*size:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')
        f = w * 1.75
        s += f'<path d="M{gap*.5:.1f} 0L{-gap*.9:.1f} {-f:.1f}L{-gap*.35:.1f} 0L{-gap*.9:.1f} {f:.1f}Z" fill="{dark}"/>'
        s += f'<ellipse rx="{gap*.82:.1f}" ry="{w:.1f}" fill="{c}"/>'
        s += f'<path d="M{gap*.6:.1f} 0L{-gap*.5:.1f} {-w*.42:.1f}V{w*.42:.1f}Z" fill="{mix(c, "#ffffff", .45)}" opacity=".75"/>'
        parts.append(ride(s, i))
    z = size
    P = lambda *v: " ".join(f"{x*z:.1f}" for x in v)
    half = lambda m: (
        f'<path d="M{P(-4, 6*m)}Q{P(-16, 10*m, -27, 19*m)}Q{P(-19, 9*m, -8, 2*m)}Z" fill="{GOLD}"/>'
        f'<path d="M{P(-6, 9*m)}L{P(-22, 13*m)}L{P(-13, 6*m)}L{P(-25, 5*m)}L{P(-8, 1*m)}Z" fill="{mix(TEAL, INK, .35)}"/>'
        f'<path d="M{P(17, 4*m)}Q{P(25, 17*m, 8, 22*m)}Q{P(-3, 25*m, -9, 31*m)}" fill="none" stroke="{GOLD}" stroke-width="{1.5*z:.1f}" stroke-linecap="round"/>')
    head = (half(1) + half(-1) +
            f'<path d="M{P(-10, 0)}Q{P(-9, -11, 2, -10.5)}Q{P(9, -9, 13, -6)}Q{P(22, -6.5, 23, 0)}Q{P(22, 6.5, 13, 6)}Q{P(9, 9, 2, 10.5)}Q{P(-9, 11, -10, 0)}Z" fill="{TEAL}"/>'
            f'<path d="M{P(-7, 0)}L{P(4, -3.2)}L{P(18, 0)}L{P(4, 3.2)}Z" fill="{mix(TEAL, "#ffffff", .55)}"/>'
            f'<g fill="{INK}"><ellipse cx="{5*z:.1f}" cy="{-6*z:.1f}" rx="{3.4*z:.1f}" ry="{2.4*z:.1f}"/><ellipse cx="{5*z:.1f}" cy="{6*z:.1f}" rx="{3.4*z:.1f}" ry="{2.4*z:.1f}"/>'
            f'<circle cx="{19*z:.1f}" cy="{-2.2*z:.1f}" r="{.9*z:.1f}"/><circle cx="{19*z:.1f}" cy="{2.2*z:.1f}" r="{.9*z:.1f}"/></g>'
            f'<g fill="{GOLD}"><circle cx="{6*z:.1f}" cy="{-6*z:.1f}" r="{1.5*z:.1f}"/><circle cx="{6*z:.1f}" cy="{6*z:.1f}" r="{1.5*z:.1f}"/></g>')
    parts.append(ride(head, 0))
    return defs, "".join(parts)
