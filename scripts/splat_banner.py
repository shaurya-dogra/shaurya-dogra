"""Render the profile banner: a real Gaussian-splat scene, resampled onto a
voxel grid and drawn as round dots, spinning slowly. Output is an animated
WebP per theme, with the name and tagline drawn into the frame.

    python3 scripts/splat_banner.py path/to/scene.splat

.splat layout (antimatter15 format), 32 bytes per splat:
    float32 x,y,z | float32 sx,sy,sz | uint8 r,g,b,a | uint8 quat[4]
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = os.path.join(os.path.dirname(__file__), "..", "assets")
SS = 2                          # supersample factor for anti-aliasing
OUT_W, OUT_H = 1245, 510        # 1.5x of the 830x340 layout
W, H = OUT_W * SS, OUT_H * SS
U = W / 830                     # layout unit -> pixels
FRAMES, MS = 96, 75
VOXEL = 0.045
RADIUS = 3.8

THEMES = {
    "dark": dict(bg=(13, 17, 23), text=(230, 237, 243), sub=(139, 148, 158), ter=(110, 118, 129), line=(33, 38, 45)),
    "light": dict(bg=(246, 243, 236), text=(31, 35, 40), sub=(89, 99, 110), ter=(140, 149, 159), line=(208, 215, 222)),
}
ACCENT = (255, 106, 43)

SANS = "/System/Library/Fonts/SFNS.ttf"
MONO = "/System/Library/Fonts/SFNSMono.ttf"


# Focus region: the train is the long raised strip. Dots are fine inside it
# (so it reads clearly) and get coarser with distance (so the ground and the
# edges show the splat structure).
LEVELS = [0.018, 0.03, 0.045, 0.065]       # voxel size per level
FILL = [0.72, 0.5, 0.42, 0.38]
DIM = [0.0, 0.25, 0.45, 0.65]           # mix toward background per level           # dot radius / voxel size per level
AXIS = np.array([0.89, 0.45])            # train's long axis in xz (from a top-down view)
CENTER = np.array([0.2, -0.25])
HALF_LEN, HALF_W = 3.9, 0.72


def load(path):
    d = np.fromfile(path, dtype=np.uint8).reshape(-1, 32)
    pos = d[:, :12].copy().view(np.float32).reshape(-1, 3).astype(np.float64)
    rgba = d[:, 24:28].astype(np.float64)
    pos -= np.median(pos[rgba[:, 3] > 110], axis=0)
    near = (np.linalg.norm(pos, axis=1) < RADIUS) & (rgba[:, 3] > 40)
    pos, rgb, alpha = pos[near], rgba[near, :3], rgba[near, 3]
    pos[:, 1] *= -1                                   # splat files are y-down
    ground = np.percentile(pos[:, 1], 15)
    raised = pos[:, 1] > ground + 0.15
    xz = pos[:, [0, 2]] - CENTER
    along = np.abs(xz[:, 0] * AXIS[0] + xz[:, 1] * AXIS[1])
    across = np.abs(-xz[:, 0] * AXIS[1] + xz[:, 1] * AXIS[0])
    dist = np.maximum(np.maximum(along - HALF_LEN, across - HALF_W), 0)
    level = np.where(dist < 0.45, 1, np.where(dist < 1.1, 2, 3))
    level[(dist == 0) & (pos[:, 1] < ground + 2.2)] = 0
    level[(level > 0) & (alpha <= 110)] = -1          # faint splats only kept on the train
    Ps, Cs, Rs, Ls = [], [], [], []
    for lv, vox in enumerate(LEVELS):
        m = level == lv
        if not m.any():
            continue
        p, c = pos[m], rgb[m]
        key = np.floor(p / vox).astype(np.int64)
        _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
        inv = inv.ravel()
        n = cnt.size
        P = np.zeros((n, 3)); C = np.zeros((n, 3))
        np.add.at(P, inv, p); np.add.at(C, inv, c)
        P /= cnt[:, None]; C /= cnt[:, None]
        good = cnt >= (1 if lv == 0 else 3)
        P, C = P[good], C[good]
        Ps.append(P); Cs.append(C); Rs.append(np.full(len(P), FILL[lv] * vox)); Ls.append(np.full(len(P), lv))
        print(f"  level {lv}: {len(P)} dots")
    P, C, R, L = (np.concatenate(a) for a in (Ps, Cs, Rs, Ls))
    P[:, 1] -= np.percentile(P[:, 1], 50) - 0.1
    print(f"{len(P)} dots")
    return P, np.clip(C, 0, 255).astype(np.uint8), R, L


def font(path, px, weight=None):
    f = ImageFont.truetype(path, int(px))
    if weight and path == SANS:
        try:
            f.set_variation_by_axes([100, min(96, max(17, px / U * 0.9)), 400, weight])
        except Exception:
            pass
    return f


def overlay(theme):
    t = THEMES[theme]
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # fade so the text side stays clean
    grad = np.zeros((H, W, 4), np.uint8)
    x = np.linspace(0, 1, W)
    a = np.clip((0.66 - x) / 0.2, 0, 1) ** 0.8
    grad[..., :3] = t["bg"]
    grad[..., 3] = (a * 255).astype(np.uint8)[None, :]
    ov = Image.alpha_composite(ov, Image.fromarray(grad, "RGBA"))
    d = ImageDraw.Draw(ov)
    d.text((48 * U, 92 * U), "PHYSICAL AI  ·  ROBOTICS  ·  COMPUTER VISION",
           font=font(MONO, 12.5 * U), fill=t["ter"])
    d.text((46 * U, 112 * U), "Shaurya Dogra", font=font(SANS, 56 * U, 620), fill=t["text"])
    f2 = font(SANS, 22 * U, 420)
    d.text((48 * U, 190 * U), "To live in the future", font=f2, fill=t["sub"])
    d.text((48 * U, 219 * U), "and build the difference.", font=f2, fill=t["sub"])
    r = 3.5 * U
    d.ellipse((52 * U - r, 290 * U - r, 52 * U + r, 290 * U + r), fill=ACCENT)
    d.text((64 * U, 282 * U), "computer engineering student", font=font(MONO, 12.5 * U), fill=t["ter"])
    d.text((808 * U, 318 * U), "gaussian splat · voxel-resampled", font=font(MONO, 10 * U),
           fill=t["ter"], anchor="ra")
    return ov


def render(P, C, R, L, theme, ov):
    t = THEMES[theme]
    cx, cy, f = 640 * U, 175 * U, 285 * U
    pitch = -0.38
    dist = 6.2
    frames = []
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, W - 1, H - 1), radius=int(12 * U), fill=255)
    for i in range(FRAMES):
        yaw = 2 * math.pi * i / FRAMES
        cyw, syw = math.cos(yaw), math.sin(yaw)
        x = P[:, 0] * cyw - P[:, 2] * syw
        z = P[:, 0] * syw + P[:, 2] * cyw
        y = P[:, 1]
        cp, sp = math.cos(pitch), math.sin(pitch)
        y, z = y * cp - z * sp, y * sp + z * cp
        z = z + dist
        ok = z > 0.5
        sx = cx + f * x[ok] / z[ok]
        sy = cy - f * y[ok] / z[ok]
        rad = np.minimum(R[ok] * f / z[ok], 2.6 * U)
        dim = np.array(DIM)[L[ok]]
        col = C[ok]
        depth = z[ok]
        order = np.argsort(-depth)
        img = Image.new("RGB", (W, H), t["bg"])
        d = ImageDraw.Draw(img)
        # atmospheric fade toward background with depth
        k = np.clip((depth - (dist - 3)) / 6, 0, 0.65)
        k = (dim + (1 - dim) * k)[:, None]
        col = (col * (1 - k) + np.array(t["bg"]) * k).astype(np.uint8)
        for j in order:
            rr = rad[j]
            d.ellipse((sx[j] - rr, sy[j] - rr, sx[j] + rr, sy[j] + rr), fill=tuple(col[j]))
        img = Image.alpha_composite(img.convert("RGBA"), ov)
        bgimg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        bgimg.paste(img, (0, 0), mask)
        ImageDraw.Draw(bgimg).rounded_rectangle((0, 0, W - 1, H - 1), radius=int(12 * U),
                                                outline=t["line"] + (255,), width=SS)
        frames.append(bgimg.resize((OUT_W, OUT_H), Image.LANCZOS))
        if i % 16 == 0:
            print(f"  {theme} frame {i}/{FRAMES}")
    path = os.path.join(OUT, f"train-{theme}.webp")
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=MS, loop=0,
                   quality=82, method=6, lossless=False)
    frames[0].save(os.path.join(OUT, f"splat-{theme}-still.png"))
    print(f"{path}: {os.path.getsize(path) / 1e6:.2f} MB")


if __name__ == "__main__":
    P, C, R, L = load(sys.argv[1])
    for th in sys.argv[2:] or THEMES:
        render(P, C, R, L, th, overlay(th))
