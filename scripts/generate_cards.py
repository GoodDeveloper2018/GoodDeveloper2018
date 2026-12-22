"""Generate self-hosted SVG cards for the GitHub profile README.

Uses the GitHub GraphQL API. Token from GH_TOKEN env (falls back to `gh auth token`).
With a token that can read private repos, private language bytes are included in the
aggregate (repo names are never written out).
"""
import json, math, os, subprocess, urllib.request, collections, datetime as dt
from pathlib import Path

USER = "GoodDeveloper2018"
OUT = Path(__file__).resolve().parent.parent / "assets"
OUT.mkdir(exist_ok=True)

BG, PANEL, BORDER = "#0d1117", "#111827", "#1f2937"
TEXT, MUTED, ACCENT = "#e6edf3", "#8b949e", "#7c5cff"
LANG_COLORS = {
    "Python": "#3572A5", "Jupyter Notebook": "#DA5B0B", "JavaScript": "#f1e05a",
    "Java": "#b07219", "TypeScript": "#3178c6", "PLpgSQL": "#336790", "HTML": "#e34c26",
    "CSS": "#663399", "TeX": "#3D6117", "C#": "#178600", "C++": "#f34b7d", "Shell": "#89e051",
}
SKIP_LANGS = {"Dockerfile", "Makefile", "Batchfile", "PowerShell"}


def token():
    t = os.environ.get("GH_TOKEN")
    if t:
        return t
    return subprocess.check_output(["gh", "auth", "token"], text=True).strip()


def gql(query, variables=None):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers={"Authorization": f"bearer {token()}", "User-Agent": "profile-cards"},
    )
    with urllib.request.urlopen(req) as r:
        data = json.load(r)
    if "errors" in data:
        raise RuntimeError(data["errors"])
    return data["data"]


def fetch():
    repos, cursor = [], None
    while True:
        d = gql("""query($login:String!,$cursor:String){ user(login:$login){
            repositories(first:100, after:$cursor, ownerAffiliations:OWNER, isFork:false){
              pageInfo{hasNextPage endCursor}
              nodes{ stargazerCount languages(first:20){edges{size node{name}}} } } } }""",
                {"login": USER, "cursor": cursor})["user"]["repositories"]
        repos += d["nodes"]
        if not d["pageInfo"]["hasNextPage"]:
            break
        cursor = d["pageInfo"]["endCursor"]
    u = gql("""query($login:String!){ user(login:$login){
        followers{totalCount} createdAt
        contributionsCollection{ totalCommitContributions restrictedContributionsCount
          totalPullRequestContributions totalIssueContributions
          contributionCalendar{ totalContributions weeks{contributionDays{date contributionCount weekday}} } } } }""",
            {"login": USER})["user"]
    return repos, u


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def card(w, h, body, title):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Segoe UI, Ubuntu, Helvetica, Arial, sans-serif">
<defs><linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#7c5cff"/><stop offset="1" stop-color="#22d3ee"/></linearGradient>
<style>.t{{fill:{TEXT}}} .m{{fill:{MUTED}}} .fade{{opacity:0;animation:f .6s ease forwards}} @keyframes f{{to{{opacity:1}}}}</style></defs>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="12" fill="{BG}" stroke="{BORDER}"/>
<text x="24" y="36" class="t" font-size="17" font-weight="600">{esc(title)}</text>
<rect x="24" y="46" width="44" height="3" rx="1.5" fill="url(#g)"/>
{body}
</svg>"""


def languages_svg(repos):
    tot = collections.Counter()
    for r in repos:
        for e in r["languages"]["edges"]:
            if e["node"]["name"] not in SKIP_LANGS:
                tot[e["node"]["name"]] += e["size"]
    s = sum(tot.values()) or 1
    top = tot.most_common(8)
    other = s - sum(v for _, v in top)
    if other > 0:
        top.append(("Other", other))
    cx, cy, R, r = 130, 160, 88, 56
    parts, a0 = [], -math.pi / 2
    for i, (name, v) in enumerate(top):
        frac = v / s
        a1 = a0 + frac * 2 * math.pi
        large = 1 if a1 - a0 > math.pi else 0
        p = lambda a, rad: (cx + rad * math.cos(a), cy + rad * math.sin(a))
        (x0, y0), (x1, y1) = p(a0, R), p(a1, R)
        (x2, y2), (x3, y3) = p(a1, r), p(a0, r)
        col = LANG_COLORS.get(name, "#6e7681")
        parts.append(f'<path class="fade" style="animation-delay:{i*.08:.2f}s" fill="{col}" stroke="{BG}" stroke-width="2" '
                     f'd="M{x0:.1f},{y0:.1f} A{R},{R} 0 {large} 1 {x1:.1f},{y1:.1f} L{x2:.1f},{y2:.1f} A{r},{r} 0 {large} 0 {x3:.1f},{y3:.1f}Z"/>')
        a0 = a1
    parts.append(f'<text x="{cx}" y="{cy-2}" text-anchor="middle" class="t" font-size="22" font-weight="700">{len(tot)}</text>')
    parts.append(f'<text x="{cx}" y="{cy+18}" text-anchor="middle" class="m" font-size="12">languages</text>')
    y = 78
    for i, (name, v) in enumerate(top):
        pct = v / s * 100
        col = LANG_COLORS.get(name, "#6e7681")
        bw = max(2, 170 * pct / 100 / (top[0][1] / s))
        parts.append(f'<g class="fade" style="animation-delay:{.3+i*.06:.2f}s">'
                     f'<circle cx="262" cy="{y-4}" r="5" fill="{col}"/>'
                     f'<text x="274" y="{y}" class="t" font-size="13">{esc(name)}</text>'
                     f'<text x="476" y="{y}" class="m" font-size="12" text-anchor="end">{pct:.1f}%</text>'
                     f'<rect x="274" y="{y+5}" width="202" height="4" rx="2" fill="{PANEL}"/>'
                     f'<rect x="274" y="{y+5}" width="{bw*202/170:.1f}" height="4" rx="2" fill="{col}"/></g>')
        y += 25
    return card(500, max(280, y + 12), "\n".join(parts), "Language Distribution (by bytes)")


def stats_svg(repos, u):
    cc = u["contributionsCollection"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    streak = best = cur = 0
    for d in days:
        cur = cur + 1 if d["contributionCount"] else 0
        best = max(best, cur)
    for d in reversed(days):
        if d["contributionCount"]:
            streak += 1
        elif d["date"] != dt.date.today().isoformat():
            break
    items = [
        ("Contributions (1y)", cc["contributionCalendar"]["totalContributions"]),
        ("Commits", cc["totalCommitContributions"] + cc["restrictedContributionsCount"]),
        ("Repositories", len(repos)),
        ("Stars earned", sum(r["stargazerCount"] for r in repos)),
        ("Languages used", len({e["node"]["name"] for r in repos for e in r["languages"]["edges"]})),
        ("Years on GitHub", dt.date.today().year - int(u["createdAt"][:4])),
    ]
    parts = []
    for i, (k, v) in enumerate(items):
        col, row = i % 3, i // 3
        x, y = 24 + col * 158, 72 + row * 78
        parts.append(f'<g class="fade" style="animation-delay:{i*.08:.2f}s">'
                     f'<rect x="{x}" y="{y}" width="146" height="66" rx="10" fill="{PANEL}" stroke="{BORDER}"/>'
                     f'<text x="{x+14}" y="{y+34}" font-size="24" font-weight="700" fill="url(#g)">{v}</text>'
                     f'<text x="{x+14}" y="{y+54}" class="m" font-size="12">{esc(k)}</text></g>')
    return card(500, 240, "\n".join(parts), "GitHub Stats")


def heatmap_svg(u):
    weeks = u["contributionsCollection"]["contributionCalendar"]["weeks"]
    mx = max((d["contributionCount"] for w in weeks for d in w["contributionDays"]), default=1) or 1
    shades = ["#161b22", "#2e1f6b", "#4b32b8", "#7c5cff", "#22d3ee"]
    parts, size, gap = [], 13, 3
    for wi, w in enumerate(weeks):
        for d in w["contributionDays"]:
            c = d["contributionCount"]
            lvl = 0 if c == 0 else min(4, 1 + int(3 * c / mx))
            parts.append(f'<rect x="{24+wi*(size+gap)}" y="{64+d["weekday"]*(size+gap)}" width="{size}" height="{size}" rx="3" '
                         f'fill="{shades[lvl]}"><title>{d["date"]}: {c}</title></rect>')
    w = 24 * 2 + len(weeks) * (size + gap)
    return card(w, 64 + 7 * (size + gap) + 20, "\n".join(parts), "Contribution Heatmap")


if __name__ == "__main__":
    repos, u = fetch()
    (OUT / "languages.svg").write_text(languages_svg(repos), encoding="utf-8")
    (OUT / "stats.svg").write_text(stats_svg(repos, u), encoding="utf-8")
    # heatmap_svg(u) is available but not used in the README
    print("wrote", [p.name for p in OUT.glob("*.svg")])
