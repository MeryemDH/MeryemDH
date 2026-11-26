"""Génère assets/visits.svg : la carte « Visites du profil ».

Le comptage est fait par hits.sh (image invisible dans le README).
Ce script, lancé chaque jour par .github/workflows/profile-cards.yml :
  1. lit le total actuel sur hits.sh,
  2. l'ajoute à l'historique data/visits.json,
  3. redessine la carte (total, +7 jours, barres des 30 derniers jours).

Usage : python scripts/visits.py <utilisateur_github>   (ou sans argument : redessine seulement)
"""
import datetime as dt
import json
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "visits.json"
OUT = ROOT / "assets" / "visits.svg"
N = 30  # nombre de jours affichés dans le graphique


def fetch_total(user):
    url = f"https://hits.sh/github.com/{user}.svg"
    req = urllib.request.Request(url, headers={"User-Agent": "profile-visits-card"})
    with urllib.request.urlopen(req, timeout=20) as r:
        svg = r.read().decode("utf-8", "replace")
    texts = re.findall(r"<text[^>]*>([^<]+)</text>", svg)
    for t in reversed(texts):
        m = re.fullmatch(r"\s*([\d.,]+)\s*([kKmM]?)\s*", t)
        if m:
            n = float(m.group(1).replace(",", ""))
            n *= {"k": 1e3, "m": 1e6}.get(m.group(2).lower(), 1)
            return int(n)
    raise ValueError("compteur introuvable dans la réponse de hits.sh")


def load():
    if DATA.exists():
        return json.loads(DATA.read_text(encoding="utf-8"))
    return {"history": []}


def fr(n):
    return f"{n:,}".replace(",", " ")


def render(history, today):
    totals = {h["date"]: h["total"] for h in history}
    total = history[-1]["total"] if history else None

    # visites par jour = différence entre deux relevés consécutifs
    days = [today - dt.timedelta(days=i) for i in range(N - 1, -1, -1)]
    daily = []
    for d in days:
        cur, prev = totals.get(d.isoformat()), totals.get((d - dt.timedelta(days=1)).isoformat())
        daily.append(max(cur - prev, 0) if cur is not None and prev is not None else None)

    week_ago = [h["total"] for h in history if h["date"] <= (today - dt.timedelta(days=7)).isoformat()]
    base = week_ago[-1] if week_ago else (history[0]["total"] if history else None)
    week = total - base if total is not None and base is not None else None

    W, H = 1200, 250
    peak = max([v for v in daily if v] or [1])
    bars = []
    bx, top, bottom = 412, 70, 196
    gap = 6
    bw = (W - 40 - bx - gap * (N - 1)) / N
    for i, v in enumerate(daily):
        x = round(bx + i * (bw + gap), 1)
        if v is None:
            bars.append(f'<rect x="{x}" y="{bottom - 6}" width="{bw:.1f}" height="6" rx="3" fill="#ffffff" fill-opacity=".08"/>')
        else:
            h = max(6, round((bottom - top) * v / peak))
            last = i == len(daily) - 1
            bars.append(f'<rect x="{x}" y="{bottom - h}" width="{bw:.1f}" height="{h}" rx="5" fill="{"url(#hot)" if last else "url(#bar)"}"/>')

    big = fr(total) if total is not None else "—"
    week_txt = f"+{fr(week)} cette semaine" if week is not None else "Démarrage du suivi"
    week_w = round(48 + 7.8 * len(week_txt))
    updated = today.strftime("%d/%m/%Y")

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Visites du profil : {big}">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#0d0b1e"/><stop offset="60%" stop-color="#1a1035"/><stop offset="100%" stop-color="#2a0f3a"/></linearGradient>
    <linearGradient id="num" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#c4b5fd"/><stop offset="50%" stop-color="#f0abfc"/><stop offset="100%" stop-color="#fda4af"/></linearGradient>
    <linearGradient id="pill" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#8b5cf6"/><stop offset="100%" stop-color="#ec4899"/></linearGradient>
    <linearGradient id="bar" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#a855f7"/><stop offset="100%" stop-color="#a855f7" stop-opacity=".35"/></linearGradient>
    <linearGradient id="hot" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#f0abfc"/><stop offset="100%" stop-color="#ec4899" stop-opacity=".5"/></linearGradient>
    <radialGradient id="orb"><stop offset="0%" stop-color="#ec4899" stop-opacity=".28"/><stop offset="100%" stop-color="#ec4899" stop-opacity="0"/></radialGradient>
    <radialGradient id="orb2"><stop offset="0%" stop-color="#8b5cf6" stop-opacity=".32"/><stop offset="100%" stop-color="#8b5cf6" stop-opacity="0"/></radialGradient>
    <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" stroke="#ffffff" stroke-opacity=".035"/></pattern>
    <clipPath id="c"><rect width="{W}" height="{H}" rx="22"/></clipPath>
    <style>
      .f{{font-family:'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif}}
      .m{{font-family:'SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace}}
      .fade{{animation:up .8s ease-out backwards}}
      @keyframes up{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:translateY(0)}}}}
      .eye{{animation:blink 4s ease-in-out infinite;transform-origin:center;transform-box:fill-box}}
      @keyframes blink{{0%,92%,100%{{transform:scaleY(1)}}96%{{transform:scaleY(.1)}}}}
    </style>
  </defs>
  <g clip-path="url(#c)">
    <rect width="{W}" height="{H}" fill="url(#bg)"/>
    <rect width="{W}" height="{H}" fill="url(#grid)"/>
    <circle cx="{W}" cy="0" r="230" fill="url(#orb)"/>
    <circle cx="0" cy="{H}" r="220" fill="url(#orb2)"/>
    <g class="fade">
      <rect x="40" y="30" width="34" height="34" rx="10" fill="#a78bfa" fill-opacity=".14" stroke="#a78bfa" stroke-opacity=".5"/>
      <g transform="translate(12,6)"><g class="eye" fill="none" stroke="#f0abfc" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M36 41s3.6-6 9-6 9 6 9 6-3.6 6-9 6-9-6-9-6z"/><circle cx="45" cy="41" r="2.6"/></g></g>
      <text x="88" y="52" class="m" font-size="14" font-weight="700" fill="#a78bfa" letter-spacing="2.5">VISITES DU PROFIL</text>
      <text x="40" y="146" class="f" font-size="72" font-weight="800" fill="url(#num)" letter-spacing="-2">{big}</text>
      <text x="43" y="174" class="f" font-size="16" fill="#a5a1c2">visites au total</text>
      <g transform="translate(40,192)"><rect width="{week_w}" height="32" rx="16" fill="url(#pill)" fill-opacity=".9"/>
        <path d="M15 19l4-4 3 3 5-6" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        <text x="36" y="21" class="f" font-size="13.5" font-weight="700" fill="#ffffff">{week_txt}</text></g>
      <rect x="380" y="30" width="1" height="{H - 60}" fill="#ffffff" fill-opacity=".08"/>
      <text x="{W - 40}" y="52" text-anchor="end" class="m" font-size="12.5" fill="#7c7a99">màj {updated}</text>
      {"".join(bars)}
      <text x="{bx}" y="222" class="m" font-size="12.5" fill="#8b87a8">{N} derniers jours</text>
      <text x="{W - 40}" y="222" text-anchor="end" class="m" font-size="12.5" fill="#8b87a8">aujourd'hui ↑</text>
    </g>
  </g>
  <rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="22" fill="none" stroke="#a78bfa" stroke-opacity=".28"/>
</svg>
'''
    OUT.write_text(svg, encoding="utf-8")


def main():
    today = dt.date.today()
    data = load()
    hist = data["history"]
    if len(sys.argv) > 1:
        try:
            total = fetch_total(sys.argv[1])
            hist = [h for h in hist if h["date"] != today.isoformat()]
            hist.append({"date": today.isoformat(), "total": total})
            hist = hist[-60:]
            print(f"total = {total}")
        except Exception as e:  # on garde la dernière carte plutôt que de casser
            print(f"hits.sh indisponible ({e}), carte redessinée avec l'historique existant")
        data["history"] = hist
        DATA.parent.mkdir(exist_ok=True)
        DATA.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    render(hist, today)


if __name__ == "__main__":
    main()
