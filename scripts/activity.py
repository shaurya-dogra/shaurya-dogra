"""Draw the last year of contributions as a dot grid that matches the banner:
one dot per day, empty days small and grey, active days larger and orange.

    GH_TOKEN=... python3 scripts/activity.py <github-login>
"""
import json
import os
import subprocess
import sys
from datetime import date

OUT = os.path.join(os.path.dirname(__file__), "..", "assets")
MONO = "ui-monospace,'SF Mono',SFMono-Regular,Menlo,Consolas,monospace"
ACCENT = "#ff6a2b"
THEMES = {
    "dark": dict(bg="#0d1117", line="#21262d", empty="#2a313b", ter="#6e7681", text="#e6edf3"),
    "light": dict(bg="#f6f3ec", line="#d0d7de", empty="#d6d2c8", ter="#8c959f", text="#1f2328"),
}
QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount}}}}}}"""


def fetch(login):
    out = subprocess.check_output(
        ["gh", "api", "graphql", "-f", f"query={QUERY}", "-f", f"login={login}"], text=True)
    cal = json.loads(out)["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return cal["totalContributions"], cal["weeks"]


def mix(a, b, t):
    a = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def draw(total, weeks, theme):
    t = THEMES[theme]
    W, H = 830, 196
    x0, y0, pitch = 48, 56, (830 - 96) / 53
    peak = max([d["contributionCount"] for w in weeks for d in w["contributionDays"]] + [1])
    dots, months, last_month = [], [], None
    for wi, w in enumerate(weeks):
        for d in w["contributionDays"]:
            dt = date.fromisoformat(d["date"])
            n = d["contributionCount"]
            cx = x0 + wi * pitch + pitch / 2
            cy = y0 + dt.isoweekday() % 7 * pitch + pitch / 2
            if n == 0:
                dots.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="1.6" fill="{t["empty"]}"/>')
            else:
                k = (n / peak) ** 0.5
                r = 2.6 + 2.8 * k
                dots.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{mix(t["empty"], ACCENT, 0.45 + 0.55 * k)}"/>')
        first = date.fromisoformat(w["contributionDays"][0]["date"])
        if first.month != last_month and first.day <= 7:
            months.append(f'<text x="{x0 + wi * pitch + 2:.1f}" y="{y0 - 14}" font-family="{MONO}" font-size="11" fill="{t["ter"]}">{first.strftime("%b").lower()}</text>')
            last_month = first.month
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{total} contributions in the last year">
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" fill="{t["bg"]}" stroke="{t["line"]}"/>
{"".join(months)}
{"".join(dots)}
<text x="48" y="{H - 22}" font-family="{MONO}" font-size="12" fill="{t["ter"]}"><tspan fill="{t["text"]}">{total}</tspan> contributions in the last year</text>
<text x="{W - 48}" y="{H - 22}" font-family="{MONO}" font-size="12" fill="{t["ter"]}" text-anchor="end">one dot per day</text>
</svg>'''
    with open(os.path.join(OUT, f"activity-{theme}.svg"), "w") as f:
        f.write(svg)


if __name__ == "__main__":
    total, weeks = fetch(sys.argv[1] if len(sys.argv) > 1 else "shaurya-dogra")
    for th in THEMES:
        draw(total, weeks, th)
    print(f"{total} contributions, {len(weeks)} weeks")
