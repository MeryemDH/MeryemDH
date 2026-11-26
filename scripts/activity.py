"""Génère assets/activity.svg : la carte « Mon activité ».

Données lues via l'API GraphQL de GitHub (jeton GITHUB_TOKEN du workflow) :
contributions des 12 derniers mois, commits, pull requests, dépôts, série
de jours actifs et langages les plus utilisés dans tes dépôts.

Usage : GITHUB_TOKEN=... python scripts/activity.py <utilisateur_github>
        python scripts/activity.py            (sans argument : carte vide de démarrage)
"""
import datetime as dt
import json
import os
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "activity.svg"

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100, privacy: PUBLIC) {
      totalCount
      nodes { stargazerCount languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
  }
}"""

LANG_COLORS = ["#a855f7", "#ec4899", "#6366f1", "#f0abfc", "#22d3ee", "#fda4af"]
LEVELS = ["#1e1838", "#4c1d95", "#7c3aed", "#c026d3", "#f0abfc"]
MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def fetch(login, token):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
        "Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-activity-card"})
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.loads(r.read())
    if "errors" in res:
        raise RuntimeError(res["errors"])
    u = res["data"]["user"]
    cc = u["contributionsCollection"]
    days = [(d["date"], d["contributionCount"]) for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    langs = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    return {
        "total": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "repos": u["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
        "days": days,
        "langs": langs,
    }


def streaks(days):
    cur = best = run = 0
    for i, (_, c) in enumerate(days):
        run = run + 1 if c else 0
        best = max(best, run)
    # série actuelle : on tolère que la journée d'aujourd'hui soit encore vide
    seq = [c for _, c in days]
    if seq and seq[-1] == 0:
        seq = seq[:-1]
    for c in reversed(seq):
        if not c:
            break
        cur += 1
    return cur, best


def fr(n):
    return "—" if n is None else f"{n:,}".replace(",", " ")


def render(d):
    W, H = 1200, 500
    empty = d is None
    days = d["days"] if d else []
    cur, best = streaks(days) if days else (None, None)

    # ---------- KPI tiles ----------
    kpis = [
        ("Contributions", "sur 12 mois", d and d["total"], '<path d="M-7 4l4-5 3 3 6-8" /><path d="M2-6h4v4"/>'),
        ("Commits", "sur 12 mois", d and d["commits"], '<circle r="3.5"/><path d="M-9 0h5.5M3.5 0H9"/>'),
        ("Pull requests", "sur 12 mois", d and d["prs"], '<circle cx="-4" cy="-6" r="2.2"/><circle cx="-4" cy="6" r="2.2"/><circle cx="5" cy="6" r="2.2"/><path d="M-4-3.8v7.6M5 3.8V-2a3 3 0 0 0-3-3H0"/>'),
        ("Dépôts publics", f"{fr(d['stars'])} étoiles" if d else "étoiles —", d and d["repos"], '<path d="M-6-8h10a2 2 0 0 1 2 2v14H-4a2 2 0 0 1-2-2z"/><path d="M-6 6a2 2 0 0 1 2-2h10"/>'),
    ]
    tiles = []
    tw, gap = 266, 18
    for i, (label, sub, val, icon) in enumerate(kpis):
        x = 40 + i * (tw + gap)
        tiles.append(f'''<g transform="translate({x},84)">
      <rect width="{tw}" height="100" rx="16" fill="#0b0918" fill-opacity=".82" stroke="#a78bfa" stroke-opacity=".22"/>
      <rect x="18" y="18" width="36" height="36" rx="11" fill="#a78bfa" fill-opacity=".14" stroke="#a78bfa" stroke-opacity=".45"/>
      <g transform="translate(36,36)" fill="none" stroke="#f0abfc" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{icon}</g>
      <text x="66" y="33" class="f" font-size="13.5" font-weight="600" fill="#c4c0dc">{label}</text>
      <text x="66" y="50" class="m" font-size="11.5" fill="#7c7a99">{sub}</text>
      <text x="18" y="86" class="f" font-size="30" font-weight="800" fill="url(#num)" letter-spacing="-1">{fr(val)}</text>
    </g>''')

    # ---------- heatmap (52 semaines) ----------
    cell, step = 15, 19
    hx, hy = 128, 238
    lgx = hx + 52 * step - 5 * 19 - 34
    today = dt.date.today()
    start = today - dt.timedelta(days=today.weekday() + 51 * 7)  # lundi, il y a 51 semaines
    counts = dict(days)
    peak = max([c for _, c in days] or [1]) or 1
    rects, month_labels, last_month = [], [], None
    for w in range(52):
        for wd in range(7):
            day = start + dt.timedelta(days=w * 7 + wd)
            if day > today:
                continue
            c = counts.get(day.isoformat(), 0)
            lvl = 0 if not c else min(4, 1 + int(3 * c / peak))
            rects.append(f'<rect x="{hx + w * step}" y="{hy + wd * step}" width="{cell}" height="{cell}" rx="4" fill="{LEVELS[lvl]}"/>')
        first = start + dt.timedelta(days=w * 7)
        if first.month != last_month and w < 50:
            month_labels.append(f'<text x="{hx + w * step}" y="{hy - 10}" class="m" font-size="11.5" fill="#8b87a8">{MONTHS[first.month - 1]}</text>')
            last_month = first.month
    wd_labels = "".join(f'<text x="{hx - 12}" y="{hy + i * step + 12}" text-anchor="end" class="m" font-size="11.5" fill="#8b87a8">{t}</text>'
                        for i, t in ((0, "lun"), (2, "mer"), (4, "ven")))
    legend = "".join(f'<rect x="{lgx + i * 19}" y="{hy + 7 * step + 6}" width="13" height="13" rx="3.5" fill="{c}"/>' for i, c in enumerate(LEVELS))
    legend += (f'<text x="{lgx - 8}" y="{hy + 7 * step + 17}" text-anchor="end" class="m" font-size="11" fill="#8b87a8">moins</text>'
               f'<text x="{lgx + 5 * 19 + 2}" y="{hy + 7 * step + 17}" class="m" font-size="11" fill="#8b87a8">plus</text>')

    # ---------- langages ----------
    ly = 432
    langs = sorted((d["langs"] if d else {}).items(), key=lambda kv: -kv[1])
    total = sum(v for _, v in langs) or 1
    top = langs[:5]
    rest = sum(v for _, v in langs[5:])
    if rest:
        top.append(("Autres", rest))
    bar, legend_l = [], []
    bx, bw = 40, 1120
    if top:
        x = bx
        for i, (name, v) in enumerate(top):
            w = bw * v / total
            bar.append(f'<rect x="{x:.1f}" y="{ly}" width="{max(w - 3, 2):.1f}" height="12" fill="{LANG_COLORS[i % 6]}"/>')
            x += w
        lx = bx
        for i, (name, v) in enumerate(top):
            label = f"{name} {100 * v / total:.1f}%"
            legend_l.append(f'<circle cx="{lx + 6}" cy="{ly + 38}" r="5" fill="{LANG_COLORS[i % 6]}"/><text x="{lx + 18}" y="{ly + 43}" class="f" font-size="13.5" font-weight="600" fill="#e9e5ff">{name} <tspan font-weight="400" fill="#8b87a8">{100 * v / total:.1f}%</tspan></text>')
            lx += 40 + 8.2 * len(label)
    else:
        bar.append(f'<rect x="{bx}" y="{ly}" width="{bw}" height="12" fill="#ffffff" fill-opacity=".08"/>')
        legend_l.append(f'<text x="{bx}" y="{ly + 43}" class="f" font-size="13.5" fill="#8b87a8">Les données apparaîtront après le premier lancement du workflow « Update profile cards ».</text>')

    streak_txt = f"Série actuelle : {fr(cur)} j" if cur is not None else "Série actuelle : —"
    best_txt = f"Record : {fr(best)} j" if best is not None else "Record : —"
    s1w, s2w = round(40 + 7.3 * len(streak_txt)), round(40 + 7.3 * len(best_txt))
    updated = today.strftime("%d/%m/%Y")

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Activité GitHub de MeryemDH">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#0d0b1e"/><stop offset="60%" stop-color="#1a1035"/><stop offset="100%" stop-color="#2a0f3a"/></linearGradient>
    <linearGradient id="num" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#c4b5fd"/><stop offset="50%" stop-color="#f0abfc"/><stop offset="100%" stop-color="#fda4af"/></linearGradient>
    <linearGradient id="pill" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#8b5cf6"/><stop offset="100%" stop-color="#ec4899"/></linearGradient>
    <radialGradient id="orb"><stop offset="0%" stop-color="#ec4899" stop-opacity=".25"/><stop offset="100%" stop-color="#ec4899" stop-opacity="0"/></radialGradient>
    <radialGradient id="orb2"><stop offset="0%" stop-color="#8b5cf6" stop-opacity=".3"/><stop offset="100%" stop-color="#8b5cf6" stop-opacity="0"/></radialGradient>
    <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" stroke="#ffffff" stroke-opacity=".035"/></pattern>
    <clipPath id="c"><rect width="{W}" height="{H}" rx="24"/></clipPath>
    <clipPath id="barclip"><rect x="{bx}" y="{ly}" width="{bw}" height="12" rx="6"/></clipPath>
    <style>
      .f{{font-family:'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif}}
      .m{{font-family:'SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace}}
      .fade{{animation:up .8s ease-out backwards}}
      @keyframes up{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:translateY(0)}}}}
      .dot{{animation:p 2s ease-in-out infinite}}@keyframes p{{50%{{opacity:.35}}}}
    </style>
  </defs>
  <g clip-path="url(#c)">
    <rect width="{W}" height="{H}" fill="url(#bg)"/>
    <rect width="{W}" height="{H}" fill="url(#grid)"/>
    <circle cx="{W}" cy="0" r="300" fill="url(#orb)"/>
    <circle cx="0" cy="{H}" r="300" fill="url(#orb2)"/>
    <g class="fade">
      <text x="40" y="52" class="f" font-size="20" font-weight="700" fill="#f5f3ff">@MeryemDH</text>
      <text x="178" y="52" class="m" font-size="12.5" fill="#8b87a8">· 12 derniers mois · màj {updated}</text>
      <g transform="translate({W - 40 - s1w - s2w - 10},30)"><rect width="{s1w}" height="30" rx="15" fill="url(#pill)"/>
        <circle class="dot" cx="17" cy="15" r="4.5" fill="#ffffff"/>
        <text x="30" y="20" class="f" font-size="13" font-weight="700" fill="#ffffff">{streak_txt}</text></g>
      <g transform="translate({W - 40 - s2w},30)"><rect width="{s2w}" height="30" rx="15" fill="#ffffff" fill-opacity=".06" stroke="#a78bfa" stroke-opacity=".45"/>
        <text x="{s2w / 2}" y="20" text-anchor="middle" class="f" font-size="13" font-weight="600" fill="#ddd6fe">{best_txt}</text></g>
      {"".join(tiles)}
      {"".join(month_labels)}{wd_labels}
      {"".join(rects)}
      {legend}
      <text x="40" y="{ly - 14}" class="f" font-size="14" font-weight="700" fill="#f5f3ff">Langages les plus utilisés</text>
      <g clip-path="url(#barclip)">{"".join(bar)}</g>
      {"".join(legend_l)}
    </g>
  </g>
  <rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="24" fill="none" stroke="#a78bfa" stroke-opacity=".25"/>
</svg>
'''
    OUT.write_text(svg, encoding="utf-8")


def main():
    data = None
    if len(sys.argv) > 1:
        token = os.environ.get("GITHUB_TOKEN")
        try:
            data = fetch(sys.argv[1], token)
            print(f"contributions = {data['total']}")
        except Exception as e:
            print(f"API GitHub indisponible ({e}) : carte inchangée")
            return
    render(data)


if __name__ == "__main__":
    main()
