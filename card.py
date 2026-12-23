"""Genera dark.svg y light.svg para el README de perfil."""
import calendar
import html
import io
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageOps

USERNAME = "JerePonce-ai"
BIRTHDATE = date(2003, 6, 11)
QUITAR_FONDO = True  # pon False si el retrato sale recortado

INFO = [
    ("OS", "CachyOS"),
    ("Uptime", None),  # se calcula solo
    ("Host", "Lima, Peru"),
    ("Kernel", "dev-2026"),
    ("IDE", "VS Code, Android Studio"),
    None,
    ("Languages.Programming", "TypeScript, JavaScript, Python, Java"),
    ("Languages.Computer", "HTML, CSS, SQL, JSON, YAML, Markdown"),
    ("Frameworks", "Spring Boot, Flutter, React Native, .NET"),
    ("Data.Infra", "SQL Server, MySQL, Firebase, Docker"),
    ("Languages.Real", "Spanish, English"),
    None,
    ("Hobbies.Hardware", "PC Builds, Networking"),
    ("Hobbies.Software", "Frontend Dev, UI/UX, Responsive Design"),
]
CONTACT = [
    ("Email", "jeremyponce60@gmail.com"),
    ("X", "@jeremyponce11"),
    ("Instagram", "jere.my_au"),
]

THEMES = {
    "dark": dict(bg="#161b22", fg="#e6edf3", muted="#565e68", key="#79b8ff", val="#c3d5c3"),
    "light": dict(bg="#f6f8fa", fg="#1f2328", muted="#aab1ba", key="#0969da", val="#24503a"),
}


def uptime(birth, today):
    months = (today.year - birth.year) * 12 + today.month - birth.month
    if today.day < birth.day:
        months -= 1
    y, m = divmod(birth.month - 1 + months, 12)
    y, m = birth.year + y, m + 1
    anchor = date(y, m, min(birth.day, calendar.monthrange(y, m)[1]))
    parts = [(months // 12, "year"), (months % 12, "month"), ((today - anchor).days, "day")]
    return ", ".join(f"{n} {u}{'' if n == 1 else 's'}" for n, u in parts)


def gql(query, token, **variables):
    r = requests.post(
        "https://api.github.com/graphql",
        json={"query": query, "variables": variables},
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    if "errors" in data:
        raise RuntimeError(data["errors"])
    return data["data"]


def github_stats(token):
    base = """query($login:String!, $cursor:String) { user(login:$login) {
      id createdAt followers{totalCount} pullRequests{totalCount}
      repositories(ownerAffiliations:OWNER, isFork:false, first:100, after:$cursor) {
        totalCount pageInfo{hasNextPage endCursor}
        nodes{ name stargazerCount } } } }"""
    repos, cursor = [], None
    while True:
        user = gql(base, token, login=USERNAME, cursor=cursor)["user"]
        page = user["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]

    contrib = """query($login:String!, $from:DateTime!, $to:DateTime!) { user(login:$login) {
      contributionsCollection(from:$from, to:$to) {
        totalCommitContributions contributionCalendar{totalContributions} } } }"""
    now = datetime.now(timezone.utc)
    commits = total = 0
    for year in range(int(user["createdAt"][:4]), now.year + 1):
        end = now if year == now.year else datetime(year, 12, 31, 23, 59, 59, tzinfo=timezone.utc)
        c = gql(contrib, token, login=USERNAME, **{
            "from": f"{year}-01-01T00:00:00Z", "to": end.strftime("%Y-%m-%dT%H:%M:%SZ")
        })["user"]["contributionsCollection"]
        commits += c["totalCommitContributions"]
        total += c["contributionCalendar"]["totalContributions"]

    loc = """query($owner:String!, $name:String!, $uid:ID!, $cursor:String) {
      repository(owner:$owner, name:$name) { defaultBranchRef { target { ... on Commit {
        history(first:100, after:$cursor, author:{id:$uid}) {
          pageInfo{hasNextPage endCursor} nodes{additions deletions} } } } } } }"""
    add = rem = 0
    for repo in repos:
        cursor = None
        for _ in range(20):  # tope: 2000 commits por repo
            ref = gql(loc, token, owner=USERNAME, name=repo["name"],
                      uid=user["id"], cursor=cursor)["repository"]["defaultBranchRef"]
            if not ref:
                break
            h = ref["target"]["history"]
            add += sum(n["additions"] for n in h["nodes"])
            rem += sum(n["deletions"] for n in h["nodes"])
            if not h["pageInfo"]["hasNextPage"]:
                break
            cursor = h["pageInfo"]["endCursor"]

    return dict(
        repos=page["totalCount"], stars=sum(r["stargazerCount"] for r in repos),
        commits=commits, contributions=total, prs=user["pullRequests"]["totalCount"],
        followers=user["followers"]["totalCount"], add=add, rem=rem,
    )


def load_photo():
    """Usa photo.png si existe; si no, tu avatar de GitHub."""
    if Path("photo.png").exists():
        return Image.open("photo.png").convert("RGB")
    r = requests.get(f"https://github.com/{USERNAME}.png?size=400", timeout=30)
    r.raise_for_status()
    return Image.open(io.BytesIO(r.content)).convert("RGB")


def ascii_art(img, dark, cols=60, rows=30):
    img = ImageOps.fit(img, (400, 400))
    gray = ImageOps.autocontrast(img.convert("L"), cutoff=1)
    mask = Image.new("L", img.size, 255)
    if QUITAR_FONDO:
        work = img.copy()
        key = (255, 0, 254)
        for seed in [(0, 0), (399, 0), (0, 200), (399, 200)]:
            if work.getpixel(seed) != key:
                ImageDraw.floodfill(work, seed, key, thresh=40)
        mask.putdata([0 if p == key else 255 for p in work.getdata()])
    if not dark:
        gray = ImageOps.invert(gray)
    gray = Image.composite(gray, Image.new("L", img.size, 0), mask)
    small = gray.resize((cols, rows))
    ramp = " .,:;i!rxj*%#M@"
    px = list(small.getdata())
    return ["".join(ramp[p * (len(ramp) - 1) // 255] for p in px[i:i + cols])
            for i in range(0, len(px), cols)]


def span(cls, text):
    return f'<tspan class="{cls}">{html.escape(str(text), quote=False)}</tspan>'


def kv(key, value):
    dots = "." * max(2, 23 - len(key))
    return span("muted", ". ") + span("key", key + ":") + span("muted", f" {dots} ") + span("val", value)


def header(title):
    return span("hdr", title) + span("muted", " " + "─" * (68 - len(title)))


def stat_line(pairs):
    return span("muted", ". ") + span("muted", "  |  ").join(
        span("key", k + ": ") + span("val", v) for k, v in pairs)


def build_lines(stats):
    today = datetime.now(timezone(timedelta(hours=-5))).date()
    lines = [header("jeremy@github")]
    for item in INFO:
        if item is None:
            lines.append("")
        else:
            k, v = item
            lines.append(kv(k, v or uptime(BIRTHDATE, today)))
    lines += ["", header("Contact")] + [kv(k, v) for k, v in CONTACT]
    if stats:
        def shown(*pairs):  # oculta los contadores en cero
            return [(k, f"{stats[s]:,}") for k, s in pairs if stats[s]]
        lines += ["", header("GitHub Stats")]
        for group in (
            shown(("Repos", "repos"), ("Commits", "commits"), ("Contributions", "contributions")),
            shown(("Pull requests", "prs"), ("Stars", "stars"), ("Followers", "followers")),
        ):
            if group:
                lines.append(stat_line(group))
        lines.append(span("muted", ". ") + span("key", "Lines of code: ")
                     + span("val", f"{stats['add'] - stats['rem']:,}  (")
                     + span("add", f"+{stats['add']:,}") + span("val", ", ")
                     + span("del", f"-{stats['rem']:,}") + span("val", ")"))
    return lines


def render(theme, lines, art):
    c = THEMES[theme]
    height = 40 + len(lines) * 19
    top = (height - len(art) * 10.8) / 2 + 9
    art_svg = "".join(
        f'<text class="art" x="24" y="{top + i * 10.8:.1f}" textLength="324" '
        f'lengthAdjust="spacingAndGlyphs" xml:space="preserve">{html.escape(row)}</text>'
        for i, row in enumerate(art))
    info = "".join(
        f'<text x="375" y="{34 + i * 19}" xml:space="preserve">{line}</text>'
        for i, line in enumerate(lines) if line)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" viewBox="0 0 1000 {height}">
<style>
text{{font-family:Consolas,'DejaVu Sans Mono',Menlo,monospace;font-size:13.5px;fill:{c["fg"]}}}
.art{{font-size:9px}}.hdr{{font-weight:700}}.muted{{fill:{c["muted"]}}}
.key{{fill:{c["key"]}}}.val{{fill:{c["val"]}}}.add{{fill:#3fb950}}.del{{fill:#f85149}}
</style>
<rect width="1000" height="{height}" rx="14" fill="{c["bg"]}"/>
{art_svg}{info}
</svg>'''


if __name__ == "__main__":
    token = os.getenv("GH_TOKEN")
    stats = github_stats(token) if token else None
    lines = build_lines(stats)
    photo = load_photo()
    for theme in THEMES:
        Path(f"{theme}.svg").write_text(render(theme, lines, ascii_art(photo, theme == "dark")), encoding="utf-8")
    print("Listo: dark.svg y light.svg")
