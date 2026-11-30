#!/usr/bin/env python3
"""Generate the animated SVGs used by the profile README.

Runs nightly in .github/workflows/profile.yml. Needs GH_TOKEN for the
GitHub GraphQL API (the workflow's GITHUB_TOKEN is enough).
Writes assets/*-dark.svg and assets/*-light.svg.
"""
import datetime as dt
import json
import os
import urllib.request
from html import escape

USER = "elfaz2"
NAME = "Elfaz Aklilu"
FEATURED = ["vue-3d-dice-roller", "bemo-draggable-task"]
OUT = os.path.join(os.path.dirname(__file__), "..", "assets")

SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"

THEMES = {
    "dark": dict(
        bg="#0d1117", panel="#161b22", border="#30363d", text="#e6edf3", muted="#8b949e",
        a1="#10b981", a2="#3b82f6", a3="#a78bfa", glow=0.55,
        heat=["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"],
        kw="#ff7b72", st="#a5d6ff", fn="#d2a8ff", cm="#8b949e", tg="#7ee787",
    ),
    "light": dict(
        bg="#ffffff", panel="#f6f8fa", border="#d0d7de", text="#1f2328", muted="#59636e",
        a1="#059669", a2="#2563eb", a3="#7c3aed", glow=0.28,
        heat=["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
        kw="#cf222e", st="#0a3069", fn="#8250df", cm="#6e7781", tg="#116329",
    ),
}

LANG_COLORS = {
    "PHP": "#777bb4", "Vue": "#41b883", "JavaScript": "#f1e05a", "TypeScript": "#3178c6",
    "Blade": "#f7523f", "Shell": "#89e051", "CSS": "#663399", "HTML": "#e34c26",
    "SCSS": "#c6538c", "Python": "#3572a5", "Dart": "#00b4ab", "Kotlin": "#a97bff",
}
LEVEL = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


# --------------------------------------------------------------------------- data

def gql(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {os.environ['GH_TOKEN']}", "User-Agent": "profile-builder"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if "errors" in body:
        raise RuntimeError(body["errors"])
    return body["data"]


def fetch():
    base = gql(
        """query($u:String!){user(login:$u){
          followers{totalCount}
          contributionsCollection{contributionYears}
          repositories(ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC,first:100){
            totalCount
            nodes{name description stargazerCount forkCount url
              primaryLanguage{name color}
              repositoryTopics(first:4){nodes{topic{name}}}
              languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}""",
        u=USER,
    )["user"]

    days, years = [], {}
    for year in sorted(base["contributionsCollection"]["contributionYears"]):
        cal = gql(
            """query($u:String!,$f:DateTime!,$t:DateTime!){user(login:$u){
              contributionsCollection(from:$f,to:$t){contributionCalendar{totalContributions
                weeks{contributionDays{date contributionCount}}}}}}""",
            u=USER, f=f"{year}-01-01T00:00:00Z", t=f"{year}-12-31T23:59:59Z",
        )["user"]["contributionsCollection"]["contributionCalendar"]
        years[year] = cal["totalContributions"]
        days += [d for w in cal["weeks"] for d in w["contributionDays"]]

    recent = gql(
        """query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{
          totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}}}}""",
        u=USER,
    )["user"]["contributionsCollection"]["contributionCalendar"]

    # streaks over every day we know about
    counts = {}
    for d in days:
        counts[d["date"]] = d["contributionCount"]
    today = dt.date.today()
    longest = run = 0
    for date in sorted(counts):
        run = run + 1 if counts[date] else 0
        longest = max(longest, run)
    current, cursor = 0, today
    if not counts.get(cursor.isoformat()):
        cursor -= dt.timedelta(days=1)
    while counts.get(cursor.isoformat()):
        current += 1
        cursor -= dt.timedelta(days=1)

    langs = {}
    for repo in base["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            n = e["node"]["name"]
            langs.setdefault(n, [0, e["node"]["color"]])[0] += e["size"]
    total = sum(v[0] for v in langs.values()) or 1
    top = sorted(((n, v[0] / total, LANG_COLORS.get(n, v[1] or "#8b949e")) for n, v in langs.items()),
                 key=lambda x: -x[1])[:6]

    repos = {r["name"]: r for r in base["repositories"]["nodes"]}
    return dict(
        all_time=sum(years.values()),
        last_year=recent["totalContributions"],
        current=current,
        longest=longest,
        since=min(years),
        repos=base["repositories"]["totalCount"],
        stars=sum(r["stargazerCount"] for r in repos.values()),
        followers=base["followers"]["totalCount"],
        active_days=sum(1 for w in recent["weeks"] for x in w["contributionDays"] if x["contributionCount"]),
        years=today.year - min(years),
        langs=top,
        weeks=recent["weeks"],
        projects=[repos[n] for n in FEATURED if n in repos],
    )


# --------------------------------------------------------------------------- helpers

def svg(w, h, body, style="", defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'fill="none" role="img">\n<style>{style}</style>\n<defs>{defs}</defs>\n{body}\n</svg>\n')


def write(name, theme, content):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, f"{name}-{theme}.svg"), "w") as f:
        f.write(content)


def fmt(n):
    return f"{n:,}"


# --------------------------------------------------------------------------- hero

CODE = [
    [("cm", "// routes/api.php")],
    [("fn", "Route"), ("tx", "::"), ("fn", "apiResource"), ("tx", "("), ("st", "'orders'"), ("tx", ",")],
    [("tx", "    OrderController::"), ("kw", "class"), ("tx", ");")],
    [],
    [("cm", "<!-- OrderBoard.vue -->")],
    [("tg", "<script"), ("fn", " setup"), ("tg", ">")],
    [("kw", "const"), ("tx", " { data } = "), ("kw", "await"), ("fn", " useFetch"), ("tx", "("), ("st", "'/api/orders'"), ("tx", ")")],
    [("tg", "</script>")],
    [],
    [("cm", "// ship it"), ("tx", " "), ("tg", "✓")],
]


def hero(t):
    W, H = 1200, 420
    words = ["Laravel APIs", "Vue & Nuxt apps", "SaaS platforms", "products that ship"]
    style = f"""
    .orb{{animation:drift 14s ease-in-out infinite alternate}}
    .o2{{animation-duration:18s;animation-delay:-6s}} .o3{{animation-duration:22s;animation-delay:-11s}}
    @keyframes drift{{0%{{transform:translate(0,0)}}50%{{transform:translate(60px,-30px)}}100%{{transform:translate(-40px,40px)}}}}
    .card{{animation:float 6s ease-in-out infinite}}
    @keyframes float{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-10px)}}}}
    .ln{{opacity:0;animation:in .5s ease-out forwards}}
    @keyframes in{{from{{opacity:0;transform:translateX(-8px)}}to{{opacity:1;transform:none}}}}
    .up{{opacity:0;animation:up .8s cubic-bezier(.2,.8,.2,1) forwards}}
    @keyframes up{{from{{opacity:0;transform:translateY(16px)}}to{{opacity:1;transform:none}}}}
    .w{{opacity:0;animation:rot 12s infinite}}
    @keyframes rot{{0%{{opacity:0;transform:translateY(14px)}}3%,22%{{opacity:1;transform:none}}25%,100%{{opacity:0;transform:translateY(-14px)}}}}
    .cur{{animation:blink 1s steps(1) infinite}}
    @keyframes blink{{50%{{opacity:0}}}}
    text{{font-family:{SANS}}} .m{{font-family:{MONO}}}
    """
    defs = f"""
    <clipPath id="clip"><rect width="{W}" height="{H}" rx="24"/></clipPath>
    <filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="70"/></filter>
    <pattern id="dots" width="26" height="26" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.2" fill="{t['muted']}" opacity=".35"/></pattern>
    <linearGradient id="name" x1="0" x2="1">
      <stop offset="0" stop-color="{t['a1']}"/><stop offset=".5" stop-color="{t['a2']}"/><stop offset="1" stop-color="{t['a3']}"/>
      <animateTransform attributeName="gradientTransform" type="translate" values="-0.5 0;0.5 0;-0.5 0" dur="8s" repeatCount="indefinite"/>
    </linearGradient>
    <linearGradient id="spread" spreadMethod="reflect" x1="0" x2=".5"><stop offset="0" stop-color="{t['a1']}"/><stop offset="1" stop-color="{t['a2']}"/></linearGradient>
    <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t['a1']}" stop-opacity=".7"/><stop offset=".5" stop-color="{t['border']}" stop-opacity=".2"/><stop offset="1" stop-color="{t['a3']}" stop-opacity=".7"/></linearGradient>
    """
    g = t["glow"]
    body = [f'<g clip-path="url(#clip)">',
            f'<rect width="{W}" height="{H}" fill="{t["bg"]}"/>',
            f'<g filter="url(#blur)" opacity="{g}">',
            f'<circle class="orb" cx="180" cy="90" r="190" fill="{t["a1"]}"/>',
            f'<circle class="orb o2" cx="1040" cy="360" r="210" fill="{t["a2"]}"/>',
            f'<circle class="orb o3" cx="640" cy="-40" r="170" fill="{t["a3"]}"/>',
            '</g>',
            f'<rect width="{W}" height="{H}" fill="url(#dots)"/>']

    # availability pill
    body.append(f'''<g class="up" style="animation-delay:.1s">
      <rect x="70" y="70" width="318" height="34" rx="17" fill="{t['a1']}" fill-opacity=".12" stroke="{t['a1']}" stroke-opacity=".45"/>
      <circle cx="92" cy="87" r="5" fill="{t['a1']}"/>
      <circle cx="92" cy="87" r="5" fill="none" stroke="{t['a1']}" stroke-width="2">
        <animate attributeName="r" values="5;13" dur="1.8s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values=".9;0" dur="1.8s" repeatCount="indefinite"/>
      </circle>
      <text x="108" y="92" font-size="14" font-weight="600" fill="{t['text']}">Available for remote &amp; freelance work</text>
    </g>''')
    body.append(f'<text class="up" style="animation-delay:.25s" x="66" y="190" font-size="78" font-weight="800" letter-spacing="-2" fill="url(#name)">{NAME}</text>')
    body.append(f'<text class="up" style="animation-delay:.4s" x="70" y="238" font-size="24" font-weight="500" fill="{t["text"]}" opacity=".9">Fullstack Developer · Laravel · Vue · Nuxt</text>')

    # rotating "I build ..." line, monospace so the prefix width is exact
    fs, cw = 22, 22 * 0.6
    prefix = "> I build "
    body.append(f'<g class="up" style="animation-delay:.55s"><text class="m" x="70" y="290" font-size="{fs}" fill="{t["muted"]}">{escape(prefix)}</text>')
    for i, w in enumerate(words):
        body.append(f'<text class="m w" style="animation-delay:{i * 3}s" x="{70 + cw * len(prefix):.1f}" y="290" font-size="{fs}" font-weight="700" fill="{t["a1"]}">{escape(w)}<tspan class="cur" fill="{t["a1"]}">_</tspan></text>')
    body.append('</g>')

    # chips
    x = 70
    for i, chip in enumerate(["8+ years", "30+ projects", "Addis Ababa · GMT+3"]):
        w = len(chip) * 8.4 + 28
        body.append(f'''<g class="up" style="animation-delay:{.7 + i * .12:.2f}s">
          <rect x="{x}" y="320" width="{w:.0f}" height="32" rx="8" fill="{t['panel']}" fill-opacity=".85" stroke="{t['border']}"/>
          <text class="m" x="{x + 14}" y="341" font-size="14" fill="{t['text']}">{escape(chip)}</text></g>''')
        x += w + 10

    # floating code card
    cx, cy, cwid, chei = 720, 50, 420, 318
    body.append(f'<g class="card"><g class="up" style="animation-delay:.5s">')
    body.append(f'<rect x="{cx}" y="{cy}" width="{cwid}" height="{chei}" rx="16" fill="{t["panel"]}" fill-opacity=".92" stroke="url(#edge)" stroke-width="1.5"/>')
    for i, c in enumerate(["#ff5f57", "#febc2e", "#28c840"]):
        body.append(f'<circle cx="{cx + 22 + i * 18}" cy="{cy + 22}" r="6" fill="{c}"/>')
    body.append(f'<text class="m" x="{cx + cwid / 2}" y="{cy + 27}" font-size="12" fill="{t["muted"]}" text-anchor="middle">~/projects/orders</text>')
    body.append(f'<line x1="{cx}" x2="{cx + cwid}" y1="{cy + 44}" y2="{cy + 44}" stroke="{t["border"]}"/>')
    col = dict(cm=t["cm"], kw=t["kw"], st=t["st"], fn=t["fn"], tg=t["tg"], tx=t["text"])
    for i, line in enumerate(CODE):
        y = cy + 74 + i * 24
        spans = "".join(f'<tspan fill="{col[k]}">{escape(s)}</tspan>' for k, s in line)
        body.append(f'<text class="m ln" style="animation-delay:{1 + i * .25:.2f}s" x="{cx + 22}" y="{y}" font-size="13.5">'
                    f'<tspan fill="{t["muted"]}" opacity=".5">{i + 1:>2}  </tspan>{spans}</text>')
    body.append('</g></g>')
    body.append(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="24" stroke="{t["border"]}" fill="none"/>')
    body.append('</g>')
    return svg(W, H, "\n".join(body), style, defs)


# --------------------------------------------------------------------------- terminal

TERMINAL = [
    ("cmd", "whoami"),
    ("out", [("a1", "Elfaz Aklilu"), ("tx", " — Fullstack Developer (Laravel · Vue · Nuxt)")]),
    ("cmd", "cat about.yml"),
    ("out", [("a2", "experience"), ("tx", ": 8+ years, 30+ projects shipped")]),
    ("out", [("a2", "focus"), ("tx", ":      SaaS, restaurant & food-ordering platforms, dashboards")]),
    ("out", [("a2", "backend"), ("tx", ":    Laravel, PHP, MySQL, PostgreSQL, Redis, queues")]),
    ("out", [("a2", "frontend"), ("tx", ":   Vue 3, Nuxt, TypeScript, Tailwind")]),
    ("out", [("a2", "based_in"), ("tx", ":   Addis Ababa, Ethiopia — working with teams worldwide")]),
    ("cmd", "php artisan deploy --env=production"),
    ("out", [("mu", "  ▸ building assets ........ "), ("a1", "done")]),
    ("out", [("mu", "  ▸ running migrations ..... "), ("a1", "done")]),
    ("out", [("mu", "  ▸ warming caches ......... "), ("a1", "done")]),
    ("out", [("a1", "  ✓ deployed."), ("tx", " Let's build something great together.")]),
]


def terminal(t):
    W, fs, cw, lh, top = 1200, 16, 9.6, 27, 44
    H = top + 26 + (len(TERMINAL) + 1) * lh + 18
    prompt = "elfaz@addis ~ $ "
    col = dict(a1=t["a1"], a2=t["a2"], tx=t["text"], mu=t["muted"])
    style = f"text{{font-family:{MONO}}} .cur{{animation:blink 1s steps(1) infinite}} @keyframes blink{{50%{{opacity:0}}}}"
    defs, body = [], [
        f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="{t["bg"]}" stroke="{t["border"]}"/>',
        f'<path d="M14 .5H{W - 14}a13.5 13.5 0 0 1 13.5 13.5V{top}H.5V14A13.5 13.5 0 0 1 14 .5Z" fill="{t["panel"]}"/>',
        f'<line x1="0" x2="{W}" y1="{top}" y2="{top}" stroke="{t["border"]}"/>',
    ]
    for i, c in enumerate(["#ff5f57", "#febc2e", "#28c840"]):
        body.append(f'<circle cx="{22 + i * 20}" cy="22" r="6.5" fill="{c}"/>')
    body.append(f'<text x="{W / 2}" y="27" font-size="13" fill="{t["muted"]}" text-anchor="middle">elfaz@addis: ~ — zsh</text>')

    clock = 0.6
    px = 28 + cw * len(prompt)
    for i, (kind, val) in enumerate(TERMINAL + [("end", "")]):
        y = top + 26 + (i + 0.7) * lh
        if kind == "out":
            spans = "".join(f'<tspan fill="{col[k]}">{escape(s)}</tspan>' for k, s in val)
            body.append(f'<text x="28" y="{y:.1f}" font-size="{fs}" opacity="0" xml:space="preserve">{spans}'
                        f'<set attributeName="opacity" to="1" begin="{clock:.2f}s" fill="freeze"/></text>')
            clock += 0.12
            continue
        # prompt line (typed command)
        body.append(f'<g opacity="0"><set attributeName="opacity" to="1" begin="{clock:.2f}s" fill="freeze"/>'
                    f'<text x="28" y="{y:.1f}" font-size="{fs}" xml:space="preserve"><tspan fill="{t["a1"]}" font-weight="700">elfaz@addis</tspan>'
                    f'<tspan fill="{t["a2"]}"> ~</tspan><tspan fill="{t["text"]}"> $ </tspan></text>')
        if kind == "end":
            body.append(f'<rect class="cur" x="{px:.1f}" y="{y - 14:.1f}" width="9" height="18" fill="{t["a1"]}"/></g>')
            break
        n = len(val)
        dur = n * 0.055
        steps = ";".join(f"{k * cw:.1f}" for k in range(n + 1))
        defs.append(f'<clipPath id="c{i}"><rect x="{px:.1f}" y="{y - 18:.1f}" height="26" width="0">'
                    f'<animate attributeName="width" values="{steps}" calcMode="discrete" begin="{clock + .25:.2f}s" dur="{dur:.2f}s" fill="freeze"/></rect></clipPath>')
        body.append(f'<text x="{px:.1f}" y="{y:.1f}" font-size="{fs}" fill="{t["text"]}" clip-path="url(#c{i})">{escape(val)}</text></g>')
        clock += 0.25 + dur + 0.35
    return svg(W, H, "\n".join(body), style, "".join(defs))


# --------------------------------------------------------------------------- stats

def stats(t, d):
    W, H = 1200, 520
    style = f"""text{{font-family:{SANS}}} .m{{font-family:{MONO}}}
    .tile{{opacity:0;animation:up .7s cubic-bezier(.2,.8,.2,1) forwards}}
    @keyframes up{{from{{opacity:0;transform:translateY(14px)}}to{{opacity:1;transform:none}}}}
    .c{{opacity:0;animation:pop .4s ease-out forwards}}
    @keyframes pop{{from{{opacity:0}}to{{opacity:1}}}}"""
    defs = f"""<linearGradient id="num" x1="0" x2="1"><stop offset="0" stop-color="{t['a1']}"/><stop offset="1" stop-color="{t['a2']}"/></linearGradient>"""
    body = [f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="16" fill="{t["bg"]}" stroke="{t["border"]}"/>',
            f'<text x="32" y="48" font-size="20" font-weight="700" fill="{t["text"]}">GitHub activity</text>',
            f'<text x="{W - 32}" y="48" font-size="13" fill="{t["muted"]}" text-anchor="end" class="m">updated {dt.date.today():%b %d, %Y}</text>']

    tiles = [(fmt(d["all_time"]), f"contributions since {d['since']}"),
             (fmt(d["last_year"]), "contributions this year"),
             (f"{d['longest']} days", "longest streak"),
             (f"{d['current']} day{'s' if d['current'] != 1 else ''}", "current streak"),
             (fmt(d["active_days"]), "active days this year"),
             (f"{d['years']}+ years", "shipping on GitHub")]
    for i, (num, label) in enumerate(tiles):
        x, y = 32 + (i % 3) * 212, 76 + (i // 3) * 108
        body.append(f'''<g class="tile" style="animation-delay:{.1 + i * .08:.2f}s">
          <rect x="{x}" y="{y}" width="200" height="96" rx="12" fill="{t['panel']}" stroke="{t['border']}"/>
          <text x="{x + 18}" y="{y + 48}" font-size="30" font-weight="800" fill="url(#num)">{escape(num)}</text>
          <text x="{x + 18}" y="{y + 74}" font-size="13" fill="{t['muted']}">{escape(label)}</text></g>''')

    lx, lw = 690, 478
    body.append(f'<text x="{lx}" y="96" font-size="15" font-weight="700" fill="{t["text"]}">Top languages</text>')
    for i, (name, pct, color) in enumerate(d["langs"]):
        y = 124 + i * 28
        w = max(4, lw * pct / d["langs"][0][1])
        body.append(f'''<circle cx="{lx + 6}" cy="{y - 4}" r="5" fill="{color}"/>
          <text x="{lx + 18}" y="{y}" font-size="13" fill="{t['text']}">{escape(name)}</text>
          <text x="{lx + lw}" y="{y}" font-size="12" fill="{t['muted']}" text-anchor="end" class="m">{pct * 100:.1f}%</text>
          <rect x="{lx + 110}" y="{y - 9}" width="{lw - 170}" height="8" rx="4" fill="{t['panel']}"/>
          <rect x="{lx + 110}" y="{y - 9}" width="0" height="8" rx="4" fill="{color}">
            <animate attributeName="width" from="0" to="{(lw - 170) * w / lw:.1f}" begin="{.4 + i * .1:.2f}s" dur="1.1s" fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1" keyTimes="0;1"/></rect>''')

    # contribution heatmap (last 12 months), revealed as a wave
    weeks = d["weeks"][-53:]
    cell, gap = 17, 4
    gx = (W - len(weeks) * (cell + gap) + gap) / 2
    gy = 330
    body.append(f'<text x="32" y="{gy - 16}" font-size="15" font-weight="700" fill="{t["text"]}">Last 12 months</text>')
    body.append(f'<text x="{W - 32}" y="{gy - 16}" font-size="12" fill="{t["muted"]}" text-anchor="end">{fmt(d["last_year"])} contributions</text>')
    for wi, week in enumerate(weeks):
        for day in week["contributionDays"]:
            di = dt.date.fromisoformat(day["date"]).isoweekday() % 7
            lvl = LEVEL.get(day["contributionLevel"], 0)
            body.append(f'<rect class="c" style="animation-delay:{.6 + wi * .025 + di * .02:.3f}s" x="{gx + wi * (cell + gap):.1f}" '
                        f'y="{gy + di * (cell + gap)}" width="{cell}" height="{cell}" rx="4" fill="{t["heat"][lvl]}"/>')
    return svg(W, H, "\n".join(body), style, defs)


# --------------------------------------------------------------------------- project cards

def wrap(text, width):
    lines, cur = [], ""
    for word in text.split():
        if len(cur) + len(word) + 1 > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    lines.append(cur)
    return lines[:2]


def project(t, r):
    W, H = 580, 170
    lang = (r.get("primaryLanguage") or {}).get("name") or "Vue"
    color = LANG_COLORS.get(lang, t["a1"])
    style = f"""text{{font-family:{SANS}}} .sheen{{animation:sheen 4s ease-in-out infinite}}
    @keyframes sheen{{0%{{transform:translateX(-200px)}}60%,100%{{transform:translateX({W + 200}px)}}}}"""
    defs = f"""<clipPath id="k"><rect width="{W}" height="{H}" rx="14"/></clipPath>
    <linearGradient id="sh" x1="0" x2="1"><stop offset="0" stop-color="{t['a1']}" stop-opacity="0"/><stop offset=".5" stop-color="{t['a1']}"/><stop offset="1" stop-color="{t['a1']}" stop-opacity="0"/></linearGradient>"""
    body = [f'<g clip-path="url(#k)"><rect width="{W}" height="{H}" fill="{t["panel"]}"/>',
            f'<rect class="sheen" x="0" y="0" width="200" height="3" fill="url(#sh)"/></g>',
            f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" stroke="{t["border"]}"/>',
            f'<path transform="translate(24 26) scale(1.15)" fill="{t["muted"]}" d="M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8ZM5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.087a.249.249 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z"/>',
            f'<text x="52" y="41" font-size="19" font-weight="700" fill="{t["a1"]}">{escape(r["name"])}</text>']
    for i, line in enumerate(wrap(r.get("description") or "", 62)):
        body.append(f'<text x="24" y="{76 + i * 22}" font-size="14" fill="{t["text"]}" opacity=".85">{escape(line)}</text>')
    y = H - 28
    body.append(f'<circle cx="30" cy="{y - 5}" r="6" fill="{color}"/><text x="42" y="{y}" font-size="13" fill="{t["muted"]}">{escape(lang)}</text>')
    body.append(f'<text x="{60 + len(lang) * 8}" y="{y}" font-size="13" fill="{t["muted"]}">★ {r["stargazerCount"]}</text>')
    x = W - 24
    for tp in reversed([n["topic"]["name"] for n in r["repositoryTopics"]["nodes"]][:3]):
        w = len(tp) * 7 + 20
        x -= w
        body.append(f'<rect x="{x}" y="{y - 17}" width="{w}" height="24" rx="12" fill="{t["a2"]}" fill-opacity=".12"/>'
                    f'<text x="{x + w / 2}" y="{y}" font-size="12" fill="{t["a2"]}" text-anchor="middle">{escape(tp)}</text>')
        x -= 8
    return svg(W, H, "\n".join(body), style, defs)


# --------------------------------------------------------------------------- footer

def footer(t):
    W, H = 1200, 150
    a = "M0 70 C200 30 400 110 600 70 S1000 30 1200 70 V150 H0Z"
    b = "M0 80 C200 120 400 40 600 80 S1000 120 1200 80 V150 H0Z"
    defs = f"""<linearGradient id="f" x1="0" x2="1"><stop offset="0" stop-color="{t['a1']}"/><stop offset=".5" stop-color="{t['a2']}"/><stop offset="1" stop-color="{t['a3']}"/></linearGradient>"""
    body = f"""<path d="{a}" fill="url(#f)" opacity=".25"><animate attributeName="d" values="{a};{b};{a}" dur="9s" repeatCount="indefinite"/></path>
    <path d="{b}" fill="url(#f)" opacity=".5"><animate attributeName="d" values="{b};{a};{b}" dur="7s" repeatCount="indefinite"/></path>
    <text x="600" y="128" font-family="{SANS}" font-size="16" font-weight="600" fill="#ffffff" text-anchor="middle">Thanks for stopping by — let's build something great.</text>"""
    return svg(W, H, body, "", defs)


def main():
    data = fetch()
    for name, theme in THEMES.items():
        write("hero", name, hero(theme))
        write("terminal", name, terminal(theme))
        write("stats", name, stats(theme, data))
        write("footer", name, footer(theme))
        for r in data["projects"]:
            write(f"project-{r['name']}", name, project(theme, r))
    print(json.dumps({k: v for k, v in data.items() if k not in ("weeks", "projects")}, default=str))


if __name__ == "__main__":
    main()
