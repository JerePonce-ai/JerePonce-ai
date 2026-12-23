import calendar
import html
import os
import sys
from datetime import date, datetime, timedelta, timezone
import requests

USERNAME = "JerePonce-ai"
BIRTHDATE = date(2003, 6, 11)
MAX_COMMIT_PAGES_PER_REPO = 20  # Tope de seguridad (2000 commits por repo)

HEADER_TITLE = "JerePonce-ai@github"
HEADER_WIDTH = 72
KEY_COL_WIDTH = 23

DOG_ART = [
    "⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⣠⣤⣶⣶⣶⣶⣶⣤⣄⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⣠⣴⣾⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣶⣄⡀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⣠⣴⣴⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣮⣵⣄⠀⠀⠀",
    "⠀⠀⢾⣻⣿⢿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⢿⣿⣿⡀⠀",
    "⠀⠸⣽⣻⠃⣿⡿⠋⣉⠛⣿⣿⣿⣿⣿⣿⣿⣿⣏⡟⠉⡉⢻⣿⡌⣿⣳⡥⠀",
    "⠀⢜⣳⡟⢸⣿⣷⣄⣠⣴⣿⣿⣿⣿⣿⣿⣿⣿⣿⣧⣤⣠⣼⣿⣇⢸⢧⢣⠀",
    "⠀⠨⢳⠇⣸⣿⣿⢿⣿⣿⣿⣿⡿⠿⠿⠿⢿⣿⣿⣿⣿⣿⣿⣿⣿⠀⡟⢆⠀",
    "⠀⠀⠈⠀⣾⣿⣿⣼⣿⣿⣿⣿⡀⠀⠀⠀⠀⣿⣿⣿⣿⣿⣽⣿⣿⠐⠈⠀⠀",
    "⠀⢀⣀⣼⣷⣭⣛⣯⡝⠿⢿⣛⣋⣤⣤⣀⣉⣛⣻⡿⢟⣵⣟⣯⣶⣿⣄⡀⠀",
    "⣴⣿⣿⣿⣿⣿⣿⣿⣿⣿⣷⣶⣶⣶⣾⣶⣶⣴⣾⣿⣿⣿⣿⣿⣿⢿⣿⣿⣧",
    "⣿⣿⣿⠿⢿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⠿⠿⣿⡿",
]

SYSTEM_EXTRA = [
    ("OS", "CachyOS"),
    # Uptime se inserta aquí automáticamente
    ("Host", "Lima, Peru"),
    ("Kernel", "dev-2026"),
    ("IDE", "VS Code, Android Studio"),
]

STACK = [
    ("Languages.Programming", "TypeScript, JavaScript, Python, Java"),
    ("Languages.Computer", "HTML, CSS, SQL, JSON, YAML, Markdown"),
    ("Frameworks", "Spring Boot, Flutter, React Native, .NET"),
    ("Data.Infra", "SQL Server, MySQL, Firebase, Docker"),
    ("Languages.Real", "Spanish, English"),
]

HOBBIES = [
    ("Hobbies.Hardware", "PC Builds, Networking"),
    ("Hobbies.Software", "Frontend Dev, UI/UX, Responsive Design"),
]

CONTACT = [
    ("Email", "jeremyponce60@gmail.com"),
    ("X", "@jeremyponce11"),
    ("Instagram", "jere.my_au"),
]

GQL_URL = "https://api.github.com/graphql"


def calc_uptime(birth: date, today: date) -> str:
    years = today.year - birth.year
    months = today.month - birth.month
    days = today.day - birth.day

    if days < 0:
        months -= 1
        prev_month = 12 if today.month == 1 else today.month - 1
        prev_year = today.year - 1 if today.month == 1 else today.year
        days += calendar.monthrange(prev_year, prev_month)[1]

    if months < 0:
        years -= 1
        months += 12

    def unit(n: int, singular: str) -> str:
        return f"{n} {singular}" if n == 1 else f"{n} {singular}s"

    return f"{unit(years, 'year')}, {unit(months, 'month')}, {unit(days, 'day')}"


def gql(query: str, variables: dict, headers: dict) -> dict:
    resp = requests.post(
        GQL_URL,
        json={"query": query, "variables": variables},
        headers=headers,
        timeout=30,
    )
    resp.raise_for_status()
    payload = resp.json()
    if "errors" in payload:
        raise RuntimeError(f"GraphQL error: {payload['errors']}")
    return payload["data"]


def fetch_github_stats(username: str, token: str) -> dict:
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }

    # 1. Datos base del usuario y lista completa de repos propios (no forks)
    base_query = """
    query($login: String!,$cursor: String) {
      user(login: $login) {
        id
        createdAt
        followers { totalCount }
        pullRequests { totalCount }
        repositoriesContributedTo(contributionTypes: [COMMIT, PULL_REQUEST, REPOSITORY]) {
          totalCount
        }
        repositories(ownerAffiliations: OWNER, isFork: false, first: 100, after: $cursor) {
          totalCount
          pageInfo { hasNextPage endCursor }
          nodes {
            nameWithOwner
            stargazerCount
            forkCount
            defaultBranchRef { name }
          }
        }
      }
    }
    """

    repos = []
    cursor = None
    user_id = None
    created_at = None
    followers = 0
    prs = 0
    contributed = 0
    total_repos = 0

    while True:
        data = gql(base_query, {"login": username, "cursor": cursor}, headers)["user"]
        user_id = data["id"]
        created_at = data["createdAt"]
        followers = data["followers"]["totalCount"]
        prs = data["pullRequests"]["totalCount"]
        contributed = data["repositoriesContributedTo"]["totalCount"]
        repo_conn = data["repositories"]
        total_repos = repo_conn["totalCount"]
        repos.extend(repo_conn["nodes"])

        if not repo_conn["pageInfo"]["hasNextPage"]:
            break
        cursor = repo_conn["pageInfo"]["endCursor"]

    stars = sum(r["stargazerCount"] for r in repos)
    forks = sum(r["forkCount"] for r in repos)

    # 2. Commits y contribuciones históricas (año por año desde la creación de la cuenta)
    contrib_query = """
    query($login: String!, $from: DateTime!,$to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to:$to) {
          totalCommitContributions
          restrictedContributionsCount
          contributionCalendar { totalContributions }
        }
      }
    }
    """

    start_year = datetime.fromisoformat(created_at.replace("Z", "+00:00")).year
    now_utc = datetime.now(timezone.utc)
    total_commits = 0
    total_contributions = 0

    for year in range(start_year, now_utc.year + 1):
        dt_from = f"{year}-01-01T00:00:00Z"
        dt_to = (
            now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
            if year == now_utc.year
            else f"{year}-12-31T23:59:59Z"
        )
        cc = gql(
            contrib_query,
            {"login": username, "from": dt_from, "to": dt_to},
            headers,
        )["user"]["contributionsCollection"]
        total_commits += cc["totalCommitContributions"] + cc["restrictedContributionsCount"]
        total_contributions += cc["contributionCalendar"]["totalContributions"]

    # 3. Líneas añadidas y eliminadas en tus repos propios (Net source lines)
    loc_query = """
    query($owner: String!,$name: String!, $uid: ID!,$cursor: String) {
      repository(owner: $owner, name:$name) {
        defaultBranchRef {
          target {
            ... on Commit {
              history(first: 100, after: $cursor, author: { id:$uid }) {
                pageInfo { hasNextPage endCursor }
                nodes { additions deletions }
              }
            }
          }
        }
      }
    }
    """

    additions = 0
    deletions = 0

    for repo in repos:
        if not repo.get("defaultBranchRef"):
            continue
        owner, name = repo["nameWithOwner"].split("/", 1)
        loc_cursor = None
        for _ in range(MAX_COMMIT_PAGES_PER_REPO):
            try:
                res = gql(
                    loc_query,
                    {"owner": owner, "name": name, "uid": user_id, "cursor": loc_cursor},
                    headers,
                )
            except Exception as err:
                print(f"Aviso: se omitió LOC de {repo['nameWithOwner']}: {err}")
                break

            ref = (res.get("repository") or {}).get("defaultBranchRef")
            if not ref or not ref.get("target") or "history" not in ref["target"]:
                break

            history = ref["target"]["history"]
            for node in history["nodes"]:
                additions += node.get("additions") or 0
                deletions += node.get("deletions") or 0

            if not history["pageInfo"]["hasNextPage"]:
                break
            loc_cursor = history["pageInfo"]["endCursor"]

    return {
        "repos": total_repos,
        "contributed": contributed,
        "stars": stars,
        "commits": total_commits,
        "prs": prs,
        "followers": followers,
        "forks": forks,
        "contributions": total_contributions,
        "additions": additions,
        "deletions": deletions,
        "net": additions - deletions,
    }


def esc(text: str) -> str:
    return html.escape(str(text), quote=False)


def render_header(title: str, y: int) -> str:
    dashes = "-" * max(4, HEADER_WIDTH - len(title) - 1)
    return (
        f'<text x="0" y="{y}" xml:space="preserve">'
        f'<tspan class="hdr">{esc(title)}</tspan> '
        f'<tspan class="dash">{dashes}</tspan>'
        f'</text>'
    )


def render_kv(key: str, value: str, y: int) -> str:
    dots = "." * max(1, KEY_COL_WIDTH - len(key) - 1)
    return (
        f'<text x="0" y="{y}" xml:space="preserve">'
        f'<tspan class="dot">. </tspan>'
        f'<tspan class="key">{esc(key)}:</tspan> '
        f'<tspan class="dash">{dots}</tspan> '
        f'<tspan class="val">{esc(value)}</tspan>'
        f'</text>'
    )


def render_svg(stats: dict, uptime_text: str) -> str:
    line_h = 19
    gap = 15
    y = 42
    rows = []

    rows.append(render_header(HEADER_TITLE, y))
    y += 20

    system_rows = [SYSTEM_EXTRA[0], ("Uptime", uptime_text), *SYSTEM_EXTRA[1:]]
    for k, v in system_rows:
        rows.append(render_kv(k, v, y))
        y += line_h

    y += gap
    for k, v in STACK:
        rows.append(render_kv(k, v, y))
        y += line_h

    y += gap
    for k, v in HOBBIES:
        rows.append(render_kv(k, v, y))
        y += line_h

    y += gap + 1
    rows.append(render_header("Contact", y))
    y += 20
    for k, v in CONTACT:
        rows.append(render_kv(k, v, y))
        y += line_h

    y += gap + 1
    rows.append(render_header("GitHub Stats", y))
    y += 20

    net_val = stats["net"]
    net_str = f"-{abs(net_val):,}" if net_val < 0 else f"{net_val:,}"

    rows.append(
        f'<text x="0" y="{y}" xml:space="preserve">'
        f'<tspan class="dot">. </tspan><tspan class="key">Repos:</tspan> '
        f'<tspan class="dash">.....</tspan> <tspan class="val">{stats["repos"]:,}</tspan>  '
        f'<tspan class="sep">{{</tspan><tspan class="key">Contributed:</tspan> '
        f'<tspan class="val">{stats["contributed"]:,}</tspan><tspan class="sep">}}  |  </tspan>'
        f'<tspan class="key">Project stars:</tspan> <tspan class="val">{stats["stars"]:,}</tspan>'
        f'</text>'
    )
    y += line_h

    rows.append(
        f'<text x="0" y="{y}" xml:space="preserve">'
        f'<tspan class="dot">. </tspan><tspan class="key">Commits:</tspan> '
        f'<tspan class="dash">...</tspan> <tspan class="val">{stats["commits"]:,}</tspan>  '
        f'<tspan class="sep">|  </tspan><tspan class="key">Pull requests:</tspan> '
        f'<tspan class="val">{stats["prs"]:,}</tspan>  '
        f'<tspan class="sep">|  </tspan><tspan class="key">Followers:</tspan> '
        f'<tspan class="val">{stats["followers"]:,}</tspan>'
        f'</text>'
    )
    y += line_h

    rows.append(
        f'<text x="0" y="{y}" xml:space="preserve">'
        f'<tspan class="dot">. </tspan><tspan class="key">Project forks:</tspan> '
        f'<tspan class="dash">.....</tspan> <tspan class="val">{stats["forks"]:,}</tspan>  '
        f'<tspan class="sep">|  </tspan><tspan class="key">Contributions:</tspan> '
        f'<tspan class="val">{stats["contributions"]:,}</tspan>'
        f'</text>'
    )
    y += line_h

    rows.append(
        f'<text x="0" y="{y}" xml:space="preserve">'
        f'<tspan class="dot">. </tspan><tspan class="key">Net source lines:</tspan> '
        f'<tspan class="dash">..</tspan> <tspan class="val">{net_str}</tspan>  '
        f'<tspan class="sep">(</tspan><tspan class="add">+{stats["additions"]:,}</tspan>'
        f'<tspan class="sep">, </tspan><tspan class="del">-{stats["deletions"]:,}</tspan>'
        f'<tspan class="sep">)</tspan>'
        f'</text>'
    )

    svg_height = y + 32
    svg_width = 1035

    art_step = 23
    art_h = (len(DOG_ART) - 1) * art_step
    art_y0 = (svg_height - art_h) // 2 + 6
    art_lines = "\n    ".join(
        f'<text x="36" y="{art_y0 + i * art_step}" textLength="330" '
        f'lengthAdjust="spacingAndGlyphs" xml:space="preserve">{line}</text>'
        for i, line in enumerate(DOG_ART)
    )
    info_lines = "\n    ".join(rows)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{svg_width}" height="{svg_height}" viewBox="0 0 {svg_width} {svg_height}">
  <style>
    text {{
      font-family: 'JetBrains Mono', 'DejaVu Sans Mono', 'Consolas', 'Courier New', monospace;
      font-size: 13.5px;
    }}
    .art text {{
      font-family: 'DejaVu Sans', 'Segoe UI Symbol', 'Noto Sans Symbols 2', monospace;
      font-size: 16px;
      fill: #d8dce0;
    }}
    .hdr  {{ fill: #e6edf3; font-weight: 700; }}
    .dash {{ fill: #555c63; }}
    .dot  {{ fill: #5c6670; }}
    .key  {{ fill: #7ea1c4; }}
    .val  {{ fill: #b8c9b8; }}
    .sep  {{ fill: #6e7681; }}
    .add  {{ fill: #8fb88
