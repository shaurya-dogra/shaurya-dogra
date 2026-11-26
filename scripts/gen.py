"""Generate the animated SVG assets for the profile README.

Every 3D object is a real wireframe mesh, projected with perspective and
pre-rendered into N frames that are flip-booked with CSS keyframes
(GitHub strips JS from SVGs, but CSS + SMIL animation survive).

    python3 scripts/gen.py
"""
import math
import os
import random

OUT = os.path.join(os.path.dirname(__file__), "..", "assets")
FONT = "ui-monospace,'JetBrains Mono','SF Mono',SFMono-Regular,Menlo,Consolas,monospace"
BG = "#06080c"
PANEL = "#0a0e15"
GRID = "#111a26"
CYAN = "#00e5ff"
ORANGE = "#ff6b1a"
LIME = "#b6ff3b"
DIM = "#5b6b80"
TEXT = "#e6edf3"

random.seed(7)


# ----------------------------------------------------------------- 3D core
def rot(p, yaw, pitch):
    x, y, z = p
    cy, sy = math.cos(yaw), math.sin(yaw)
    x, z = x * cy - z * sy, x * sy + z * cy
    cp, sp = math.cos(pitch), math.sin(pitch)
    y, z = y * cp - z * sp, y * sp + z * cp
    return x, y, z


def proj(p, yaw, pitch, cx, cy, s, d=7.0):
    x, y, z = rot(p, yaw, pitch)
    f = d / (d + z)
    return cx + x * s * f, cy - y * s * f, z


def circle(c, r, axis="y", n=24, rz=None):
    rz = r if rz is None else rz
    pts = []
    for i in range(n + 1):
        a = 2 * math.pi * i / n
        u, v = r * math.cos(a), rz * math.sin(a)
        if axis == "y":
            pts.append((c[0] + u, c[1], c[2] + v))
        elif axis == "x":
            pts.append((c[0], c[1] + u, c[2] + v))
        else:
            pts.append((c[0] + u, c[1] + v, c[2]))
    return pts


def box(c, w, h, d):
    x, y, z = c
    w, h, d = w / 2, h / 2, d / 2
    v = [(x + sx * w, y + sy * h, z + sz * d) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    e = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]
    return [[v[a], v[b]] for a, b in e]


def cylinder(c, r, length, axis="x", n=16, spokes=0):
    lines = []
    if axis == "x":
        a = (c[0] - length / 2, c[1], c[2])
        b = (c[0] + length / 2, c[1], c[2])
    else:  # z
        a = (c[0], c[1], c[2] - length / 2)
        b = (c[0], c[1], c[2] + length / 2)
    ax = "x" if axis == "x" else "z"
    ca, cb = circle(a, r, ax, n), circle(b, r, ax, n)
    lines += [ca, cb]
    for i in range(0, n, max(1, n // 8)):
        lines.append([ca[i], cb[i]])
    for i in range(spokes):
        k = int(i * n / spokes)
        lines.append([b, cb[k]])
    return lines


def to_path(lines, yaw, pitch, cx, cy, s):
    out = []
    for ln in lines:
        pts = [proj(p, yaw, pitch, cx, cy, s) for p in ln]
        out.append("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y, _ in pts))
    return "".join(out)


# ----------------------------------------------------------------- models
def rover():
    L = []
    L += box((0, 0.48, 0), 1.0, 0.32, 1.5)                 # chassis
    L += box((0, 0.7, -0.25), 0.7, 0.12, 0.6)              # battery deck
    for sx in (-0.62, 0.62):
        for sz in (-0.52, 0.52):
            L += cylinder((sx, 0.3, sz), 0.3, 0.2, "x", 16, spokes=6)
    L.append([(0, 0.64, 0.5), (0, 1.35, 0.5)])             # mast
    L += box((0, 1.45, 0.52), 0.42, 0.2, 0.22)             # camera head
    L.append(circle((0, 1.45, 0.64), 0.07, "z", 12))       # lens
    L.append([(-0.3, 0.7, -0.5), (-0.3, 1.15, -0.55)])     # antenna
    return L


def rover_fov():
    o = (0, 1.45, 0.64)
    far = [(-0.8, 0.2, 2.0), (0.8, 0.2, 2.0)]
    return [[o, far[0]], [o, far[1]], [far[0], far[1]]]


def hardhat():
    L = []
    for lat in (0.0, 0.3, 0.6, 0.85):
        r = math.cos(lat * math.pi / 2)
        L.append(circle((0, 0.15 + math.sin(lat * math.pi / 2) * 0.95, 0), r, "y", 28, rz=r * 1.12))
    for k in range(10):
        a = math.pi * 2 * k / 10
        arc = []
        for j in range(13):
            t = j / 12 * math.pi / 2
            arc.append((math.cos(t) * math.cos(a), 0.15 + math.sin(t) * 0.95, math.cos(t) * math.sin(a) * 1.12))
        L.append(arc)
    L.append([(0, 1.1, -1.12 * 0.0), (0, 1.1, 0.0)])
    L.append(circle((0, 0.15, 0.12), 1.38, "y", 32, rz=1.45))  # brim
    L += box((0, 0.6, 1.12), 0.34, 0.24, 0.28)                    # camera pod
    L.append(circle((0, 0.6, 1.27), 0.08, "z", 12))
    L.append(circle((0, 0.6, 1.27), 0.04, "z", 8))
    L += box((0.55, 0.45, 0.85), 0.14, 0.14, 0.14)                # IMU
    return L


def hardhat_fov():
    o = (0, 0.6, 1.27)
    a, b = (-0.8, -0.3, 2.3), (0.8, -0.3, 2.3)
    return [[o, a], [o, b], [a, b]]


def pendant():
    L = []
    L += cylinder((0, 0, 0), 0.95, 0.28, "z", 32)
    for r in (0.62, 0.38):
        L.append(circle((0, 0, 0.15), r, "z", 28))
    for k in range(6):                                       # mic grille
        a = 2 * math.pi * k / 6
        L.append([(0.38 * math.cos(a), 0.38 * math.sin(a), 0.15), (0.62 * math.cos(a), 0.62 * math.sin(a), 0.15)])
    L.append(circle((0, 0, 0.15), 0.08, "z", 10))
    L.append(circle((0, 1.12, 0), 0.17, "x", 14))            # bail
    for sx in (-1, 1):                                       # lanyard
        cord = []
        for j in range(12):
            t = j / 11
            cord.append((sx * (0.05 + 0.75 * t ** 1.4), 1.28 + 0.75 * t, -0.2 * t))
        L.append(cord)
    return L


def vault():
    L = []
    L += box((0, 0, 0), 1.4, 1.4, 1.4)
    L += box((0, 0, 0), 1.0, 1.0, 1.44)
    L.append(circle((0, 0, 0.72), 0.32, "z", 24))
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.3
        L.append([(0, 0, 0.72), (0.45 * math.cos(a), 0.45 * math.sin(a), 0.72)])
    for k in range(12):
        a = 2 * math.pi * k / 12
        L.append([(0.32 * math.cos(a), 0.32 * math.sin(a), 0.72), (0.38 * math.cos(a), 0.38 * math.sin(a), 0.72)])
    return L


def agents_orbit(phase):
    """Three small octahedra ('agents') orbiting the vault."""
    L = []
    for i, (r, tilt, sp) in enumerate([(1.55, 0.3, 1), (1.75, -0.5, 2), (1.95, 0.9, -1)]):
        a = phase * sp + i * 2.1
        c = (r * math.cos(a), r * math.sin(a) * math.sin(tilt) * 0.6, r * math.sin(a) * math.cos(tilt))
        s = 0.14
        v = [(c[0] + s, c[1], c[2]), (c[0] - s, c[1], c[2]), (c[0], c[1] + s, c[2]),
             (c[0], c[1] - s, c[2]), (c[0], c[1], c[2] + s), (c[0], c[1], c[2] - s)]
        for a_, b_ in [(0, 2), (0, 3), (0, 4), (0, 5), (1, 2), (1, 3), (1, 4), (1, 5), (2, 4), (4, 3), (3, 5), (5, 2)]:
            L.append([v[a_], v[b_]])
    return L


# ----------------------------------------------------------------- svg helpers
def flipbook_css(cls, n, period):
    pct = 100.0 / n
    return (f".{cls}{{opacity:0;animation:{cls}k {period}s steps(1,end) infinite}}"
            f"@keyframes {cls}k{{0%{{opacity:1}}{pct:.4f}%{{opacity:0}}100%{{opacity:0}}}}")


def frame_g(cls, i, n, period, inner):
    return f'<g class="{cls}" style="animation-delay:{i * period / n:.3f}s">{inner}</g>'


def hud_corners(x, y, w, h, L=18, color=CYAN, sw=2, op=0.9):
    p = (f"M{x} {y+L}V{y}H{x+L}M{x+w-L} {y}H{x+w}V{y+L}"
         f"M{x+w} {y+h-L}V{y+h}H{x+w-L}M{x+L} {y+h}H{x}V{y+h-L}")
    return f'<path d="{p}" fill="none" stroke="{color}" stroke-width="{sw}" opacity="{op}"/>'


def grid_pattern(pid, step=24, color=GRID):
    return (f'<pattern id="{pid}" width="{step}" height="{step}" patternUnits="userSpaceOnUse">'
            f'<path d="M{step} 0H0V{step}" fill="none" stroke="{color}" stroke-width="1"/></pattern>')


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def write(name, svg):
    path = os.path.join(OUT, name)
    with open(path, "w") as f:
        f.write(svg)
    print(f"{name:28s} {os.path.getsize(path) / 1024:7.1f} KB")


# ----------------------------------------------------------------- hero
def terrain():
    pts = []
    n = 32
    rocks = [(-1.9, 1.3, 0.55), (1.6, -1.6, 0.5), (2.2, 1.9, 0.45), (-1.2, -2.3, 0.4)]
    for i in range(n):
        for j in range(n):
            x = -3.2 + 6.4 * i / (n - 1) + random.uniform(-0.05, 0.05)
            z = -3.2 + 6.4 * j / (n - 1) + random.uniform(-0.05, 0.05)
            if x * x + z * z > 3.3 ** 2:
                continue
            h = 0.09 * math.sin(x * 1.3) + 0.07 * math.cos(z * 1.7)
            cost = 0.0
            for rx, rz, rh in rocks:
                dd = (x - rx) ** 2 + (z - rz) ** 2
                bump = rh * math.exp(-dd / 0.22)
                h += bump
                cost = max(cost, bump / rh)
            if x * x + z * z < 1.3:
                h *= 0.2
                cost = 0
            pts.append(((x, h, z), cost))
    return pts


def hero():
    W, H = 1200, 420
    N, T = 48, 12.0
    cx, cy, s = 860, 272, 82
    pitch = -0.42
    ter = terrain()
    rv = rover()
    fov = rover_fov()
    frames = []
    for i in range(N):
        yaw = 2 * math.pi * i / N
        bins = {0: [], 1: [], 2: []}
        for p, c in ter:
            x, y, _ = proj(p, yaw, pitch, cx, cy, s)
            b = 2 if c > 0.45 else 1 if c > 0.12 else 0
            bins[b].append(f"M{x:.0f} {y:.0f}h0")
        inner = (f'<path d="{"".join(bins[0])}" class="p0"/>'
                 f'<path d="{"".join(bins[1])}" class="p1"/>'
                 f'<path d="{"".join(bins[2])}" class="p2"/>'
                 f'<path d="{to_path(fov, yaw, pitch, cx, cy, s)}" class="fov"/>'
                 f'<path d="{to_path(rv, yaw, pitch, cx, cy, s)}" class="wire"/>')
        frames.append(frame_g("f", i, N, T, inner))

    lines = ["machines that see.", "wearables that listen.", "robots that move.", "agents that verify."]
    cyc = len(lines) * 3.0
    tagline = ""
    for k, t in enumerate(lines):
        tagline += (f'<text x="62" y="262" class="tag" style="animation-delay:{k * 3.0}s">'
                    f'<tspan fill="{ORANGE}">&gt; </tspan>{esc(t)}<tspan class="cur">_</tspan></text>')

    css = (
        flipbook_css("f", N, T)
        + f".p0{{stroke:{CYAN};stroke-opacity:.4;stroke-width:2.4;stroke-linecap:round}}"
        f".p1{{stroke:{CYAN};stroke-opacity:.75;stroke-width:2.6;stroke-linecap:round}}"
        f".p2{{stroke:{ORANGE};stroke-width:3.2;stroke-linecap:round}}"
        f".wire{{fill:none;stroke:{TEXT};stroke-width:1.3;stroke-linejoin:round;opacity:.95}}"
        f".fov{{fill:none;stroke:{ORANGE};stroke-width:1;stroke-dasharray:4 4;opacity:.6}}"
        f"text{{font-family:{FONT}}}"
        f".tag{{font-size:26px;fill:{TEXT};opacity:0;animation:tg {cyc}s infinite}}"
        f"@keyframes tg{{0%{{opacity:0;transform:translateY(8px)}}3%{{opacity:1;transform:none}}"
        f"22%{{opacity:1;transform:none}}25%{{opacity:0;transform:translateY(-8px)}}100%{{opacity:0}}}}"
        f".cur{{fill:{CYAN};animation:bl 1s steps(1) infinite}}@keyframes bl{{50%{{opacity:0}}}}"
        f".scan{{animation:sc 5s linear infinite}}@keyframes sc{{0%{{transform:translateY(0)}}100%{{transform:translateY({H}px)}}}}"
        f".ring{{transform-origin:{cx}px {cy - 4}px;animation:rg 3s ease-out infinite}}"
        f"@keyframes rg{{0%{{transform:scale(.15);opacity:.9}}100%{{transform:scale(1.6);opacity:0}}}}"
        f".g1{{animation:gl 6s infinite}}.g2{{animation:gl 6s infinite reverse}}"
        f"@keyframes gl{{0%,86%,100%{{transform:none}}88%{{transform:translate(-4px,1px)}}90%{{transform:translate(3px,-2px)}}92%{{transform:translate(-2px,0)}}}}"
        f".rec{{animation:bl 1.4s steps(1) infinite}}"
    )
    tele = [("CAM0", "30.0 fps"), ("IMU", "LOCKED"), ("COSTMAP", "0.05 m/cell"), ("CMD", "v=0.42 ω=-0.08")]
    tele_svg = ""
    x = 62
    for k, v in tele:
        tele_svg += (f'<text x="{x}" y="376" font-size="12" fill="{DIM}">{k}</text>'
                     f'<text x="{x}" y="394" font-size="14" fill="{LIME}">{esc(v)}</text>')
        x += 120 if k != "COSTMAP" else 140

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Shaurya Dogra — physical AI engineer">
<title>Shaurya Dogra — physical AI engineer</title>
<defs>{grid_pattern("g", 24)}
<linearGradient id="fade" x1="0" x2="1"><stop offset="0" stop-color="{BG}"/><stop offset=".45" stop-color="{BG}" stop-opacity=".2"/><stop offset="1" stop-color="{BG}" stop-opacity="0"/></linearGradient>
<linearGradient id="sl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{CYAN}" stop-opacity="0"/><stop offset="1" stop-color="{CYAN}" stop-opacity=".14"/></linearGradient>
<radialGradient id="vig" cx=".72" cy=".62" r=".6"><stop offset="0" stop-color="#0d2230"/><stop offset="1" stop-color="{BG}" stop-opacity="0"/></radialGradient>
<clipPath id="clip"><rect width="{W}" height="{H}" rx="14"/></clipPath>
</defs>
<style>{css}</style>
<g clip-path="url(#clip)">
<rect width="{W}" height="{H}" fill="{BG}"/>
<rect width="{W}" height="{H}" fill="url(#g)"/>
<rect width="{W}" height="{H}" fill="url(#vig)"/>
<ellipse class="ring" cx="{cx}" cy="{cy - 4}" rx="190" ry="70" fill="none" stroke="{CYAN}" stroke-width="1.5"/>
{"".join(frames)}
<rect width="640" height="{H}" fill="url(#fade)"/>
<g class="scan"><rect y="-60" width="{W}" height="60" fill="url(#sl)"/><rect y="-1" width="{W}" height="1" fill="{CYAN}" opacity=".35"/></g>

<text x="62" y="70" font-size="13" fill="{DIM}" letter-spacing="2"><tspan class="rec" fill="{ORANGE}">●</tspan> REC  //  PERCEPTION FEED  //  NODE: SHAURYA-DOGRA</text>
<text x="62" y="128" font-size="15" fill="{CYAN}" letter-spacing="4">PHYSICAL AI · ROBOTICS · WEARABLES · AGENTS</text>
<g font-size="72" font-weight="800" letter-spacing="3">
<text x="62" y="208" fill="{CYAN}" opacity=".7" class="g1">SHAURYA DOGRA</text>
<text x="62" y="208" fill="{ORANGE}" opacity=".7" class="g2">SHAURYA DOGRA</text>
<text x="62" y="208" fill="{TEXT}">SHAURYA DOGRA</text>
</g>
{tagline}
<text x="62" y="310" font-size="15" fill="{DIM}">I build software that leaves the screen —</text>
<text x="62" y="330" font-size="15" fill="{DIM}">pixels in, torque out.</text>
<line x1="62" x2="560" y1="352" y2="352" stroke="{GRID}" stroke-width="2"/>
{tele_svg}
<text x="{W - 40}" y="56" font-size="12" fill="{DIM}" text-anchor="end">OBJ_01 · UGV · vision-only nav</text>
<text x="{W - 40}" y="{H - 30}" font-size="12" fill="{DIM}" text-anchor="end"><tspan fill="{CYAN}">■</tspan> free  <tspan fill="{CYAN}" opacity=".4">■</tspan> unknown  <tspan fill="{ORANGE}">■</tspan> lethal</text>
{hud_corners(18, 18, W - 36, H - 36, 26)}
</g>
</svg>'''
    write("hero.svg", svg)


# ----------------------------------------------------------------- boot log
def boot():
    W = 1200
    lines = [
        ("$", "./boot --operator shaurya", TEXT),
        ("OK", "role ............... engineer, physical AI + full-stack", None),
        ("OK", "sensors ............ rgb · depth · imu · mic · gps(optional, not trusted)", None),
        ("OK", "now ................ teaching a rover to read terrain from ONE camera", None),
        ("OK", "also ............... wearables that listen · glasses that stream · agents that check work", None),
        ("OK", "stack .............. python · pytorch · opencv · typescript · swift · c++", None),
        ("OK", "ships to ........... edge devices, iOS, the web, and the dirt", None),
        ("OK", "belief ............. if it never touches the real world, it's a demo", None),
        ("WARN", "sleep_schedule ..... not found", None),
        ("$", "", TEXT),
    ]
    lh, top = 30, 74
    H = top + lh * len(lines) + 20
    body = ""
    for i, (tag, txt, _) in enumerate(lines):
        y = top + i * lh
        d = 0.4 + i * 0.35
        if tag == "$":
            pre = f'<tspan fill="{LIME}">shaurya@lab</tspan><tspan fill="{DIM}">:</tspan><tspan fill="{CYAN}">~</tspan><tspan fill="{DIM}">$ </tspan>'
            cur = '<tspan class="cur">█</tspan>' if not txt else ""
            body += f'<text x="34" y="{y}" class="ln" style="animation-delay:{d:.2f}s">{pre}{esc(txt)}{cur}</text>'
        else:
            col = LIME if tag == "OK" else ORANGE
            label = f"[  {tag}  ]" if tag == "OK" else f"[ {tag} ]"
            body += (f'<text x="34" y="{y}" class="ln" style="animation-delay:{d:.2f}s">'
                     f'<tspan fill="{col}">{label}</tspan> <tspan fill="{TEXT}">{esc(txt)}</tspan></text>')
    css = (f"text{{font-family:{FONT};font-size:17px}}"
           f".ln{{opacity:0;animation:in .25s ease-out forwards}}"
           f"@keyframes in{{from{{opacity:0;transform:translateX(-6px)}}to{{opacity:1;transform:none}}}}"
           f".cur{{fill:{CYAN};animation:bl 1s steps(1) infinite}}@keyframes bl{{50%{{opacity:0}}}}")
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="boot log">
<style>{css}</style>
<rect width="{W}" height="{H}" rx="14" fill="{PANEL}" stroke="{GRID}" stroke-width="2"/>
<rect width="{W}" height="40" rx="14" fill="#0d131c"/><rect y="26" width="{W}" height="14" fill="#0d131c"/>
<circle cx="30" cy="20" r="6" fill="#ff5f57"/><circle cx="50" cy="20" r="6" fill="#febc2e"/><circle cx="70" cy="20" r="6" fill="#28c840"/>
<text x="{W/2}" y="25" text-anchor="middle" fill="{DIM}" style="font-size:13px">operator.log — tty0</text>
{body}
</svg>'''
    write("boot.svg", svg)


# ----------------------------------------------------------------- section headers
def section(name, num, title, sub):
    W, H = 1200, 70
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{esc(title)}">
<style>text{{font-family:{FONT}}}.sw{{animation:sw 4s ease-in-out infinite}}@keyframes sw{{0%{{transform:translateX(0)}}50%{{transform:translateX({W - 520}px)}}100%{{transform:translateX(0)}}}}</style>
<text x="4" y="42" font-size="15" fill="{ORANGE}" letter-spacing="2">{num} //</text>
<text x="64" y="44" font-size="28" font-weight="800" fill="{CYAN}" letter-spacing="3">{esc(title)}</text>
<text x="{W - 4}" y="42" font-size="13" fill="{DIM}" text-anchor="end">{esc(sub)}</text>
<line x1="4" x2="{W - 4}" y1="62" y2="62" stroke="{GRID}" stroke-width="2"/>
<rect class="sw" x="4" y="60" width="120" height="4" fill="{CYAN}"/>
</svg>'''
    write(name, svg)


# ----------------------------------------------------------------- loop diagram
def loop():
    W, H = 1200, 330
    stages = [
        ("SENSE", ["RGB / depth cams", "IMU · GPS · mics", "ESP32 · OAK · glasses"], CYAN),
        ("PERCEIVE", ["PyTorch · YOLO", "segmentation · pose", "depth · ego-motion"], CYAN),
        ("REASON", ["costmaps · planners", "LLM agents · RAG", "multimodal memory"], ORANGE),
        ("ACT", ["(v, ω) motor cmds", "alerts · apps · APIs", "iOS · web · edge"], LIME),
    ]
    bw, bh, gap, y0 = 252, 170, 44, 44
    x0 = (W - (4 * bw + 3 * gap)) / 2
    body = ""
    for i, (name, items, col) in enumerate(stages):
        x = x0 + i * (bw + gap)
        body += f'<rect x="{x}" y="{y0}" width="{bw}" height="{bh}" rx="10" fill="{PANEL}" stroke="{GRID}" stroke-width="2"/>'
        body += hud_corners(x, y0, bw, bh, 14, col, 2, 1)
        body += f'<text x="{x + 20}" y="{y0 + 34}" font-size="12" fill="{DIM}">0{i + 1}</text>'
        body += f'<text x="{x + 46}" y="{y0 + 35}" font-size="22" font-weight="800" fill="{col}" letter-spacing="3">{name}</text>'
        for k, it in enumerate(items):
            body += f'<text x="{x + 20}" y="{y0 + 78 + k * 28}" font-size="15" fill="{TEXT}"><tspan fill="{DIM}">› </tspan>{esc(it)}</text>'
        if i < 3:
            ax = x + bw
            body += f'<path d="M{ax + 6} {y0 + bh / 2}H{ax + gap - 6}" stroke="{DIM}" stroke-width="2"/>'
            body += f'<path d="M{ax + gap - 14} {y0 + bh / 2 - 6}L{ax + gap - 6} {y0 + bh / 2}L{ax + gap - 14} {y0 + bh / 2 + 6}" fill="none" stroke="{DIM}" stroke-width="2"/>'
    # feedback loop path: from ACT bottom back to SENSE bottom
    xs = x0 + bw / 2
    xe = x0 + 3 * (bw + gap) + bw / 2
    yb = y0 + bh
    xl, xr = x0 - 18, x0 + 4 * bw + 3 * gap + 18
    loop_d = f"M{xl} {y0 - 18}H{xr}V{yb + 50}H{xl}Z"
    back = f"M{xl} {y0 - 18}H{xr}V{yb + 50}H{xl}Z"
    body = (f'<path d="{back}" fill="none" stroke="{GRID}" stroke-width="2" stroke-dasharray="6 6"/>'
            f'<text x="{W / 2}" y="{yb + 44}" text-anchor="middle" font-size="13" fill="{DIM}">feedback · the world answers back</text>'
            + body)
    packets = ""
    for k, col in enumerate([CYAN, ORANGE, LIME, CYAN]):
        packets += (f'<circle r="5" fill="{col}"><animateMotion dur="8s" repeatCount="indefinite" begin="{-k * 2}s" path="{loop_d}"/></circle>'
                    f'<circle r="11" fill="{col}" opacity=".18"><animateMotion dur="8s" repeatCount="indefinite" begin="{-k * 2}s" path="{loop_d}"/></circle>')
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="sense, perceive, reason, act loop">
<style>text{{font-family:{FONT}}}</style>
<rect width="{W}" height="{H}" rx="14" fill="{BG}"/>
{body}
<g>{packets}</g>
</svg>'''
    write("loop.svg", svg)


# ----------------------------------------------------------------- unit cards
def card(name, num, title, sub, specs, status, model_fn, accent, extra_fn=None, pitch=-0.35, scale=78, fov_fn=None):
    W, H = 590, 330
    N, T = 40, 8.0
    cx, cy = 433, 160
    frames = []
    base = model_fn()
    fov = fov_fn() if fov_fn else []
    ys = [p[1] for ln in base for p in ln]
    dy = -(min(ys) + max(ys)) / 2
    shift = lambda L: [[(p[0], p[1] + dy, p[2]) for p in ln] for ln in L]
    base, fov = shift(base), shift(fov)
    if extra_fn:
        _ef = extra_fn
        extra_fn = lambda ph: shift(_ef(ph))
    for i in range(N):
        yaw = 2 * math.pi * i / N + 0.6
        lines = base + (extra_fn(2 * math.pi * i / N) if extra_fn else [])
        inner = f'<path d="{to_path(lines, yaw, pitch, cx, cy, scale)}" class="w"/>'
        if fov:
            inner += f'<path d="{to_path(fov, yaw, pitch, cx, cy, scale)}" class="fv"/>'
        frames.append(frame_g("f", i, N, T, inner))
    spec_svg = ""
    for k, (key, val) in enumerate(specs):
        y = 142 + k * 42
        spec_svg += (f'<text x="34" y="{y}" font-size="11" fill="{DIM}" letter-spacing="1.5">{esc(key)}</text>'
                     f'<text x="34" y="{y + 16}" font-size="14" fill="{TEXT}">{esc(val)}</text>')
    css = (flipbook_css("f", N, T)
           + f".w{{fill:none;stroke:{TEXT};stroke-width:1.25;stroke-linejoin:round;stroke-linecap:round}}"
           f".fv{{fill:none;stroke:{accent};stroke-width:1;stroke-dasharray:3 4;opacity:.7}}"
           f"text{{font-family:{FONT}}}"
           f".pl{{animation:pl 2s ease-in-out infinite}}@keyframes pl{{50%{{opacity:.25}}}}"
           f".sh{{transform-origin:{cx}px {cy + 104}px;animation:sh 4s ease-in-out infinite}}@keyframes sh{{50%{{transform:scaleX(.8)}}}}")
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{esc(title)}">
<defs>{grid_pattern("g", 22)}<radialGradient id="glow" cx="{cx / W:.3f}" cy="{cy / H:.3f}" r=".45"><stop offset="0" stop-color="{accent}" stop-opacity=".16"/><stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>
<clipPath id="c"><rect width="{W}" height="{H}" rx="14"/></clipPath></defs>
<style>{css}</style>
<g clip-path="url(#c)">
<rect width="{W}" height="{H}" fill="{PANEL}"/>
<rect x="290" width="300" height="{H}" fill="url(#g)" opacity=".8"/>
<rect width="{W}" height="{H}" fill="url(#glow)"/>
<ellipse class="sh" cx="{cx}" cy="{cy + 104}" rx="110" ry="14" fill="{accent}" opacity=".12"/>
{"".join(frames)}
<text x="34" y="46" font-size="13" fill="{accent}" letter-spacing="2">UNIT {num}</text>
<text x="34" y="80" font-size="23" font-weight="800" fill="{TEXT}">{esc(title)}</text>
<text x="34" y="104" font-size="13" fill="{DIM}">{esc(sub)}</text>
{spec_svg}
<circle class="pl" cx="40" cy="{H - 30}" r="5" fill="{accent}"/>
<text x="54" y="{H - 25}" font-size="12" fill="{accent}" letter-spacing="1.5">{esc(status)}</text>
{hud_corners(300, 26, 266, 278, 14, accent, 1.5, .8)}
<text x="{W - 32}" y="{H - 34}" font-size="10" fill="{DIM}" text-anchor="end">wireframe · {N} frames · live</text>
</g>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="14" fill="none" stroke="{GRID}" stroke-width="2"/>
</svg>'''
    write(name, svg)


# ----------------------------------------------------------------- footer
def footer():
    W, H = 1200, 140
    bars = ""
    n = 96
    for i in range(n):
        x = 60 + i * (W - 120) / n
        h = 10 + 46 * abs(math.sin(i * 0.37) * math.cos(i * 0.11)) + random.uniform(0, 8)
        d = random.uniform(0, 1.6)
        col = ORANGE if i % 17 == 0 else CYAN
        bars += f'<rect x="{x:.1f}" y="{70 - h / 2:.1f}" width="5" height="{h:.1f}" rx="2.5" fill="{col}" class="b" style="animation-delay:-{d:.2f}s;transform-origin:{x + 2.5:.1f}px 70px"/>'
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="end of transmission">
<style>text{{font-family:{FONT}}}.b{{opacity:.75;animation:b 1.6s ease-in-out infinite}}@keyframes b{{0%,100%{{transform:scaleY(.25)}}50%{{transform:scaleY(1)}}}}</style>
<rect width="{W}" height="{H}" rx="14" fill="{BG}"/>
{bars}
<rect x="{W / 2 - 330}" y="52" width="660" height="36" rx="6" fill="{BG}" opacity=".92"/>
<text x="{W / 2}" y="76" text-anchor="middle" font-size="16" fill="{TEXT}" letter-spacing="3">— END OF TRANSMISSION · GO BUILD SOMETHING REAL —</text>
</svg>'''
    write("footer.svg", svg)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    hero()
    boot()
    loop()
    footer()
    section("h-loop.svg", "01", "THE LOOP", "how I think about every system")
    section("h-units.svg", "02", "FIELD UNITS", "things I've built that touch the world")
    section("h-tools.svg", "03", "TOOLCHAIN", "what's on the bench")
    section("h-telemetry.svg", "04", "TELEMETRY", "commit activity, rendered in 3D")
    card("unit-ugv.svg", "01", "Vision-Only UGV", "one camera → costmap → (v, ω)",
         [("SENSORS", "1× RGB camera. no lidar. no gps."), ("PERCEPTION", "metric traversability costmap"),
          ("TRICK", "camera pose measured every frame")],
         "FIELD-TESTED · 185 CHECKS PASSING", rover, ORANGE, fov_fn=rover_fov, scale=88, pitch=-0.4)
    card("unit-hardhat.svg", "02", "Egocentric Site Partner", "a hard hat that watches your back",
         [("SENSORS", "head-mounted first-person camera"), ("PERCEPTION", "YOLO detection + pose · hazards"),
          ("MEMORY", "structure-aware multimodal RAG")],
         "ACTIVE · SAFETY COPILOT", hardhat, CYAN, fov_fn=hardhat_fov, scale=60, pitch=-0.5)
    card("unit-pendant.svg", "03", "Always-On Pendant", "a wearable that listens & remembers",
         [("HARDWARE", "ESP32 · MEMS mic · battery"), ("TRANSPORT", "low-latency audio over the wire"),
          ("BRAIN", "speech → notes → searchable memory")],
         "R&D · IN THE LAB", pendant, LIME, scale=66, pitch=-0.2)
    card("unit-vault.svg", "04", "TrustVault Agents", "escrow where AI checks the work",
         [("CONTRACTS", "milestone-based escrow"), ("AGENTS", "3-tier QA · domain reviewers"),
          ("OUTPUT", "evidence-backed release decisions")],
         "SHIPPED · LIVE DEMO", vault, ORANGE, extra_fn=agents_orbit, scale=60, pitch=-0.4)
