"""Generate the animated SVG assets for the profile README.

Every 3D object is a wireframe mesh, projected with perspective and
pre-rendered into N frames that are flip-booked with CSS keyframes
(GitHub strips JS from SVGs, but CSS + SMIL animation survive).

    python3 scripts/gen.py
"""
import math
import re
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
            L += cylinder((sx, 0.3, sz), 0.3, 0.2, "x", 12, spokes=4)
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


def glasses():
    L = []
    for sx in (-0.55, 0.55):
        L.append(circle((sx, 0, 0), 0.42, "z", 28, rz=0.3))
        L.append(circle((sx, 0, 0.02), 0.36, "z", 24, rz=0.25))
    L.append([(-0.13, 0.08, 0), (-0.05, 0.13, 0), (0.05, 0.13, 0), (0.13, 0.08, 0)])
    for sx in (-0.97, 0.97):
        L.append([(sx, 0.12, 0), (sx * 1.02, 0.12, -1.3), (sx * 0.95, -0.12, -1.6)])
    L += box((0.9, 0.18, 0.04), 0.1, 0.1, 0.1)                   # camera
    L.append(circle((0.9, 0.18, 0.1), 0.035, "z", 8))
    L += box((-0.9, 0.18, 0.04), 0.06, 0.06, 0.06)               # led
    return L


def stereo_rig():
    L = []
    L.append(circle((0, 0, -0.2), 0.95, "y", 32, rz=1.15))          # head strap
    L.append(circle((0, 0.15, -0.2), 0.95, "y", 32, rz=1.15))
    a = []
    for j in range(17):                                              # top strap
        t = math.pi * j / 16
        a.append((0, 0.15 + 0.75 * math.sin(t), -0.2 + 1.15 * math.cos(t)))
    L.append(a)
    L += box((0, 0.1, 1.05), 1.1, 0.3, 0.26)                         # stereo bar
    for sx in (-0.36, 0.36):
        L.append(circle((sx, 0.1, 1.19), 0.1, "z", 14))
        L.append(circle((sx, 0.1, 1.19), 0.05, "z", 10))
    L += box((0, 0.1, -1.38), 0.5, 0.36, 0.2)                        # compute pack
    L.append([(0.25, 0.1, -1.28), (0.6, 0.1, -0.9)])                 # cable
    return L


def drone():
    L = []
    L += box((0, 0, 0), 0.5, 0.16, 0.62)
    for sx in (-1, 1):
        for sz in (-1, 1):
            tip = (sx * 0.95, 0.04, sz * 0.95)
            L.append([(sx * 0.2, 0.02, sz * 0.25), tip])
            L.append([tip, (tip[0], 0.14, tip[2])])
            L.append(circle((tip[0], 0.16, tip[2]), 0.42, "y", 24))
            L.append([(tip[0] - 0.36, 0.16, tip[2] + 0.06), (tip[0] + 0.36, 0.16, tip[2] - 0.06)])
            L.append([(sx * 0.18, -0.08, sz * 0.2), (sx * 0.26, -0.42, sz * 0.28)])
    L += box((0, -0.2, 0.3), 0.2, 0.18, 0.18)                        # gimbal cam
    L.append(circle((0, -0.2, 0.4), 0.05, "z", 10))
    return L


def weave():
    L = []
    for k, y in enumerate((-0.55, -0.05, 0.45)):              # stacked DB disks
        L.append(circle((0, y, 0), 0.7, "y", 28))
        L.append(circle((0, y + 0.32, 0), 0.7, "y", 28))
        for a in range(0, 360, 90):
            r = math.radians(a + 45)
            L.append([(0.7 * math.cos(r), y, 0.7 * math.sin(r)), (0.7 * math.cos(r), y + 0.32, 0.7 * math.sin(r))])
    nodes = [(1.5, 1.2, 0.3), (-1.4, 1.1, -0.4), (0.2, 1.5, -1.3), (1.2, 0.2, -1.2), (-1.3, 0.0, 1.0)]
    for n in nodes:                                            # agent nodes
        s_ = 0.1
        L += box(n, s_ * 2, s_ * 2, s_ * 2)
        L.append([n, (0, 0.77, 0)])
    L.append([nodes[0], nodes[2]])
    L.append([nodes[1], nodes[2]])
    return L


# ----------------------------------------------------------------- themes
SANS = "-apple-system,BlinkMacSystemFont,'SF Pro Display','Inter','Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,'SF Mono',SFMono-Regular,Menlo,Consolas,monospace"
ACCENT = "#ff6a2b"
THEMES = {
    "dark": dict(bg="#0d1117", surface="#11161d", line="#21262d", text="#e6edf3",
                 sub="#8b949e", ter="#565e68", free="#3a4350"),
    "light": dict(bg="#ffffff", surface="#f6f8fa", line="#d0d7de", text="#1f2328",
                  sub="#59636e", ter="#8c959f", free="#c3cad3"),
}


def write(name, svg):
    path = os.path.join(OUT, name)
    with open(path, "w") as f:
        f.write(svg)
    print(f"{name:24s} {os.path.getsize(path) / 1024:7.1f} KB")


def center_y(lines):
    ys = [p[1] for ln in lines for p in ln]
    dy = -(min(ys) + max(ys)) / 2
    return [[(p[0], p[1] + dy, p[2]) for p in ln] for ln in lines]


# ----------------------------------------------------------------- hero
def terrain():
    rnd = random.Random(7)
    pts = []
    n = 18
    rocks = [(-1.9, 1.3, 0.55), (1.6, -1.6, 0.5), (2.2, 1.9, 0.45), (-1.2, -2.3, 0.4)]
    for i in range(n):
        for j in range(n):
            x = -3.2 + 6.4 * i / (n - 1) + rnd.uniform(-0.06, 0.06)
            z = -3.2 + 6.4 * j / (n - 1) + rnd.uniform(-0.06, 0.06)
            if x * x + z * z > 3.3 ** 2:
                continue
            h = 0.09 * math.sin(x * 1.3) + 0.07 * math.cos(z * 1.7)
            cost = 0.0
            for rx, rz, rh in rocks:
                bump = rh * math.exp(-((x - rx) ** 2 + (z - rz) ** 2) / 0.22)
                h += bump
                cost = max(cost, bump / rh)
            if x * x + z * z < 1.3:
                h *= 0.2
                cost = 0
            pts.append(((x, h, z), cost))
    return pts


def hero(theme):
    t = THEMES[theme]
    W, H = 830, 340
    N, T = 48, 28.0
    cx, cy, s = 640, 196, 58
    pitch = -0.42
    ter, rv, fov = terrain(), rover(), rover_fov()
    frames = []
    for i in range(N):
        yaw = 2 * math.pi * i / N
        free, occ = [], []
        for p, c in ter:
            x, y, _ = proj(p, yaw, pitch, cx, cy, s)
            (occ if c > 0.35 else free).append(f"M{x:.0f} {y:.0f}h0")
        inner = (f'<path d="{"".join(free)}" class="pf"/><path d="{"".join(occ)}" class="po"/>'
                 f'<path d="{to_path(fov, yaw, pitch, cx, cy, s)}" class="fv"/>'
                 f'<path d="{to_path(rv, yaw, pitch, cx, cy, s)}" class="w"/>')
        inner = re.sub(r"(\d)\.\d", r"\1", inner)
        frames.append(f'<g class="f" style="animation-delay:{i * T / N:.2f}s">{inner}</g>')
    pct = 100 / N
    css = (f".f{{opacity:0;animation:k {T}s steps(1,end) infinite}}"
           f"@keyframes k{{0%{{opacity:1}}{pct:.4f}%{{opacity:0}}100%{{opacity:0}}}}"
           f"@media (prefers-reduced-motion:reduce){{.f{{animation:none}}.f:first-of-type{{opacity:1}}}}"
           f".pf{{stroke:{t['free']};stroke-width:2.2;stroke-linecap:round}}"
           f".po{{stroke:{ACCENT};stroke-width:2.6;stroke-linecap:round}}"
           f".w{{fill:none;stroke:{t['text']};stroke-width:1;stroke-linejoin:round}}"
           f".fv{{fill:none;stroke:{ACCENT};stroke-width:1;stroke-dasharray:3 4;opacity:.5}}")
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Shaurya Dogra. I solve difficult problems from AI to hardware.">
<title>Shaurya Dogra</title>
<defs><linearGradient id="fd" x1="0" x2="1"><stop offset=".38" stop-color="{t['bg']}"/><stop offset=".62" stop-color="{t['bg']}" stop-opacity="0"/></linearGradient>
<clipPath id="c"><rect width="{W}" height="{H}" rx="12"/></clipPath></defs>
<style>{css}</style>
<g clip-path="url(#c)">
<rect width="{W}" height="{H}" fill="{t['bg']}"/>
{"".join(frames)}
<rect width="{W}" height="{H}" fill="url(#fd)"/>
<text x="48" y="104" font-family="{MONO}" font-size="13" fill="{t['ter']}" letter-spacing="1.2">PHYSICAL AI · ROBOTICS · COMPUTER VISION</text>
<text x="46" y="166" font-family="{SANS}" font-size="56" font-weight="600" letter-spacing="-1.2" fill="{t['text']}">Shaurya Dogra</text>
<text x="48" y="208" font-family="{SANS}" font-size="22" letter-spacing="-0.3" fill="{t['sub']}">I solve difficult problems</text>
<text x="48" y="238" font-family="{SANS}" font-size="22" letter-spacing="-0.3" fill="{t['sub']}">from AI to hardware.</text>
<circle cx="52" cy="290" r="3.5" fill="{ACCENT}"/>
<text x="64" y="294" font-family="{MONO}" font-size="13" fill="{t['ter']}">computer engineering student</text>
</g>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" fill="none" stroke="{t['line']}"/>
</svg>'''
    write(f"banner-{theme}.svg", svg)


# ----------------------------------------------------------------- project tiles
def tile(theme, name, title, lines, meta, model, yaw=0.7, pitch=-0.35, scale=70, now=False):
    t = THEMES[theme]
    W, H = 410, 220
    mesh = to_path(center_y(model), yaw, pitch, 338, 158, scale)
    body = "".join(f'<text x="28" y="{96 + k * 24}" font-family="{SANS}" font-size="16" fill="{t["sub"]}">{ln}</text>'
                   for k, ln in enumerate(lines))
    dot = (f'<circle cx="{W - 32}" cy="42" r="3.5" fill="{ACCENT}"/>'
           f'<text x="{W - 42}" y="46" text-anchor="end" font-family="{MONO}" font-size="12" fill="{t["ter"]}">now</text>') if now else ""
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{title}">
<defs><clipPath id="c"><rect width="{W}" height="{H}" rx="12"/></clipPath></defs>
<g clip-path="url(#c)">
<rect width="{W}" height="{H}" fill="{t['surface']}"/>
<path d="{mesh}" fill="none" stroke="{t['sub']}" stroke-width="1" stroke-linejoin="round" opacity=".32"/>
<text x="28" y="54" font-family="{SANS}" font-size="22" font-weight="600" letter-spacing="-0.3" fill="{t['text']}">{title}</text>
{body}
<text x="28" y="{H - 28}" font-family="{MONO}" font-size="13" fill="{t['ter']}">{meta}</text>
{dot}
</g>
</svg>'''
    write(f"{name}-{theme}.svg", svg)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".svg"):
            os.remove(os.path.join(OUT, f))
    for th in THEMES:
        pass  # banner now rendered by splat_banner.py
        tile(th, "rover", "Your Bot, Our Navigation",
             ["Outdoor UGV autonomy with no GPS", "and no lidar. Camera to costmap."],
             "ORB-SLAM3 · ROS 2 · Orin", rover(), scale=54)
        tile(th, "glasses", "RayCon",
             ["Smart glasses that watch for PPE,", "hazards and falls on site."],
             "YOLO · RAG · STT/TTS", glasses(), scale=62, pitch=-0.3, yaw=0.9)
        tile(th, "rig", "Egocentric capture rig",
             ["Stereo-depth wearable that turns", "first-person video into datasets."],
             "stereo · pose · LeRobot", stereo_rig(), scale=46, pitch=-0.4, yaw=0.5)
        tile(th, "drone", "Drone video to 3D",
             ["One flight, no ground control.", "Georeferenced, metric 3D models."],
             "Pi3X · Sim(3) · Poisson", drone(), scale=54, pitch=-0.45, yaw=0.4)
        tile(th, "vault", "TrustVault",
             ["Milestone escrow where AI agents", "check the work before payout."],
             "agents · escrow · TypeScript", vault() + agents_orbit(0.8), scale=40, pitch=-0.4)
        tile(th, "weave", "Weave",
             ["One English prompt in. A live,", "self-updating database and API out."],
             "multi-agent · REST", weave(), scale=42, pitch=-0.35, yaw=0.6)
