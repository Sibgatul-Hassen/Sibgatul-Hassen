"""Build card_dark.svg / card_light.svg from GitHub's own API.

Personal details are in INFO below; portraits are in portrait_*.txt.
Needs a GITHUB_TOKEN environment variable (GitHub Actions supplies one).
Usage: python scripts/build_card.py
"""
import json
import os
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOGIN = "Sibgatul-Hassen"

INFO = [
    ("Sibgatul-Hassen@github", [
        ("Name", "Sibgatul Hassen"),
        ("Location", "Dhaka, Bangladesh"),
        ("Education", "B.Sc. in CSE (Data Science), UIU"),
        ("Status", "Final-year Undergrad"),
        ("Environment", "VS Code, WSL2 (Ubuntu), Docker, Git"),
    ]),
    ("Tech Stack", [
        ("Languages", "Python, C, C++, Java, PHP, Bash"),
        ("ML & Data", "Pandas, CatBoost, TabNet, DPLM, ESMFold"),
        ("Backend", "Spring Boot, JUnit 4, PITest, REST APIs"),
        ("Security/Net", "OpenSSL 3.5 (ML-KEM), tshark, Packet Tracer"),
    ]),
    ("Active Focus & Research", [
        ("Research", "Post-Quantum TLS (X25519MLKEM768) & QUIC"),
        ("Competitions", "Byte City AI, CoU Technova 2026,"),
        ("", "Aethermind Bracucc 2026, BUP Fest"),
        ("Side Quest", "CatWizard (custom ASCII terminal script)"),
    ]),
]
CONNECT = ("Connect", [
    ("GitHub", "github.com/Sibgatul-Hassen"),
    ("LinkedIn", "linkedin.com/in/sibgatul-hassen-456882282"),
])

THEMES = {
    "dark": dict(bg="#0d1117", border="#30363d", text="#c9d1d9", key="#ffa657", head="#58a6ff",
                 num="#79c0ff", dots="#484f58", accent="#7ee787", bar="#39d353", empty="#21262d",
                 grad=("#58a6ff", "#bc8cff", "#ffa657")),
    "light": dict(bg="#ffffff", border="#d0d7de", text="#24292f", key="#953800", head="#0969da",
                  num="#0550ae", dots="#afb8c1", accent="#1a7f37", bar="#2da44e", empty="#eaeef2",
                  grad=("#0969da", "#8250df", "#bc4c00")),
}

W, H = 1115, 690
LEFT, COL, RIGHT = 28, 496, W - 28
FS, ROW = 15, 21.5
CH = FS * 0.602          # widest fallback font; Consolas is narrower


def graphql(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                 "Content-Type": "application/json", "User-Agent": "profile-card"})
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get("errors"):
        raise SystemExit(f"GitHub API error: {body['errors']}")
    return body["data"]


PROFILE = """query($login: String!) { user(login: $login) {
  createdAt
  followers { totalCount }
  pullRequests { totalCount }
  issues { totalCount }
  repositoriesContributedTo(contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]) { totalCount }
  contributionsCollection {
    totalPullRequestReviewContributions
    contributionCalendar { totalContributions weeks { contributionDays { contributionCount } } }
  }
} }"""

REPOS = """query($login: String!, $after: String) { user(login: $login) {
  repositories(first: 100, after: $after, ownerAffiliations: OWNER, privacy: PUBLIC) {
    totalCount
    pageInfo { hasNextPage endCursor }
    nodes { name isFork stargazerCount forkCount
      languages(first: 20, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
  }
} }"""

YEAR = """query($login: String!, $from: DateTime!, $to: DateTime!) { user(login: $login) {
  contributionsCollection(from: $from, to: $to) { totalCommitContributions }
} }"""


def uptime(start, end):
    months = (end.year - start.year) * 12 + end.month - start.month
    days = end.day - start.day
    if days < 0:
        months -= 1
        days += (end.replace(day=1) - timedelta(days=1)).day
    parts = [(months // 12, "year"), (months % 12, "month"), (days, "day")]
    return ", ".join(f"{n} {unit}{'' if n == 1 else 's'}" for n, unit in parts)


def fetch():
    """Return (stats, weekly contribution counts) using only GitHub's API."""
    user = graphql(PROFILE, login=LOGIN)["user"]
    repos, after = [], None
    while True:
        page = graphql(REPOS, login=LOGIN, after=after)["user"]["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]

    created = datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))
    now = datetime.now(timezone.utc)
    commits = 0
    for year in range(created.year, now.year + 1):   # the API allows one year per query
        span = graphql(YEAR, login=LOGIN, **{"from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"})
        commits += span["user"]["contributionsCollection"]["totalCommitContributions"]

    own = [r for r in repos if not r["isFork"]]
    sizes = Counter()
    for r in own:
        for e in r["languages"]["edges"]:
            sizes[e["node"]["name"]] += e["size"]
    total = sum(sizes.values()) or 1
    top = min((r for r in own if r["name"] != LOGIN), key=lambda r: (-r["stargazerCount"], r["name"].lower()))
    coll = user["contributionsCollection"]
    stats = {
        "Repos": page["totalCount"],
        "Stars": sum(r["stargazerCount"] for r in own),
        "Forks": sum(r["forkCount"] for r in own),
        "Followers": user["followers"]["totalCount"],
        "Commits": commits,
        "Contributed": user["repositoriesContributedTo"]["totalCount"],
        "PRs": user["pullRequests"]["totalCount"],
        "Issues": user["issues"]["totalCount"],
        "Uptime": uptime(created.date(), now.date()),
        "Languages": ", ".join(f"{n} {round(100 * v / total)}%" for n, v in sizes.most_common(3)),
        "Top repo": f"{top['name']} ({top['stargazerCount']} ★)",
        "Contributions": coll["contributionCalendar"]["totalContributions"],
        "Reviews": coll["totalPullRequestReviewContributions"],
    }
    weeks = [sum(d["contributionCount"] for d in w["contributionDays"])
             for w in coll["contributionCalendar"]["weeks"]]
    return {k: str(v) for k, v in stats.items()}, weeks


def build(theme, s, weeks):
    t = THEMES[theme]
    portrait = (HERE / f"portrait_{theme}.txt").read_text("utf-8").splitlines()
    out = []

    def text(x, y, body, fill, extra=""):
        out.append(f'<text x="{x:.1f}" y="{y:.1f}" fill="{fill}"{extra}>{escape(body)}</text>')

    def dots(x1, x2, y):
        if x2 - x1 > 12:
            out.append(f'<line x1="{x1:.1f}" x2="{x2:.1f}" y1="{y - 1:.1f}" y2="{y - 1:.1f}" '
                       f'stroke="{t["dots"]}" stroke-width="1.5" stroke-dasharray="1.5 6"/>')

    def pair(key, val, x1, x2, y, fill):
        if key:
            text(x1, y, key, t["key"])
            dots(x1 + len(key) * CH + 8, x2 - len(val) * CH - 6, y)
        text(x2, y, val, fill, ' text-anchor="end"')

    def heading(title, x1, x2, y):
        text(x1, y, title, t["head"], ' font-weight="bold"')
        out.append(f'<line x1="{x1 + len(title) * CH + 12:.1f}" x2="{x2}" y1="{y - 4:.1f}" '
                   f'y2="{y - 4:.1f}" stroke="{t["border"]}"/>')

    # portrait: textLength pins each row's width whatever font is used
    cw = 4.5
    out.append('<g font-size="8" fill="url(#g)">')
    for i, row in enumerate(portrait):
        body = row.strip()
        if body:
            x = LEFT + (len(row) - len(row.lstrip())) * cw
            out.append(f'<text x="{x:.1f}" y="{40 + i * 9.6:.1f}" textLength="{len(body) * cw:.1f}" '
                       f'lengthAdjust="spacingAndGlyphs">{escape(body).replace(" ", chr(160))}</text>')
    out.append("</g>")

    # activity chart, drawn as bars so it cannot overflow
    lx2 = COL - 34
    heading("Last 12 Months", LEFT, lx2, 540)
    base, tall, step = 622, 62, (lx2 - LEFT) / len(weeks)
    peak = max(weeks) or 1
    for i, n in enumerate(weeks):
        # square root keeps quiet weeks visible next to very busy ones
        h = max(6, (n / peak) ** 0.5 * tall) if n else 3
        out.append(f'<rect x="{LEFT + i * step:.1f}" y="{base - h:.1f}" width="{step - 2:.1f}" '
                   f'height="{h:.1f}" rx="1" fill="{t["bar"] if n else t["empty"]}"/>')
    mid = (LEFT + lx2) / 2
    pair("Contributions", s["Contributions"], LEFT, mid - 12, 650, t["num"])
    pair("Reviews", s["Reviews"], mid + 12, lx2, 650, t["num"])

    y = 42.0

    def section(title, rows):
        nonlocal y
        heading(title, COL, RIGHT, y)
        for k, v in rows:
            y += ROW
            pair(k, v, COL, RIGHT, y, t["accent"] if k == "Status" else t["text"])
        y += ROW * 1.55

    for title, rows in INFO:
        section(title, rows)

    heading("GitHub Stats", COL, RIGHT, y)
    mid = (COL + RIGHT) / 2
    for a, b in (("Repos", "Stars"), ("Commits", "Contributed"), ("PRs", "Issues"), ("Followers", "Forks")):
        y += ROW
        pair(a, s[a], COL, mid - 14, y, t["num"])
        pair(b, s[b], mid + 14, RIGHT, y, t["num"])
    for label, k in (("Uptime", "Uptime"), ("Most used", "Languages"), ("Top repo", "Top repo")):
        y += ROW
        pair(label, s[k], COL, RIGHT, y, t["text"])
    y += ROW * 1.55
    section(*CONNECT)

    a, b, c = t["grad"]
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Sibgatul Hassen's GitHub profile card" font-family="Consolas, Menlo, 'DejaVu Sans Mono', monospace" font-size="{FS}" xml:space="preserve">
<defs><linearGradient id="g" gradientUnits="userSpaceOnUse" x1="{LEFT}" y1="480" x2="{COL - 34}" y2="120"><stop offset="0" stop-color="{a}"/><stop offset=".5" stop-color="{b}"/><stop offset="1" stop-color="{c}"/></linearGradient></defs>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="{t["bg"]}" stroke="{t["border"]}"/>
''' + "\n".join(out) + "\n</svg>\n"
    return svg


if __name__ == "__main__":
    stats, weeks = fetch()
    print(stats)
    # build both before writing, so an error never leaves a half-updated pair
    cards = {theme: build(theme, stats, weeks) for theme in THEMES}
    for theme, svg in cards.items():
        (ROOT / f"card_{theme}.svg").write_text(svg, "utf-8", newline="\n")
