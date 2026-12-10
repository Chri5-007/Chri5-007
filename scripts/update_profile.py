import datetime
import html
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET

USERNAME = "Chri5-007"
MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def get_season(dt: datetime.datetime):
    m = dt.month
    if m in (12, 1, 2):
        return ("winter", "WINTER", "Winter")
    if m in (3, 4, 5):
        return ("spring", "SPRING", "Spring")
    if m in (6, 7, 8):
        return ("summer", "SUMMER", "Summer")
    return ("autumn", "AUTUMN", "Autumn")


def build_season_effect_svg(season_key: str) -> str:
    if season_key == "winter":
        points = [(220, "s-fall-1", "0s", "#f5c6dc"), (540, "s-fall-2", "-3s", "#38bdf8"), (760, "s-fall-1", "-1.6s", "#c9a8f0")]
        parts = ['<g class="season-layer" aria-hidden="true">']
        for x, cls, delay, col in points:
            parts.append(f'      <circle class="{cls}" style="animation-delay:{delay}" cx="{x}" cy="-8" r="2.1" fill="{col}" opacity="0.72"/>')
        parts.append("    </g>")
        return "\n".join(parts)

    if season_key == "spring":
        points = [(220, "s-fall-1", "0s", "#f5c6dc"), (540, "s-fall-2", "-3s", "#e98aa6"), (760, "s-fall-1", "-1.6s", "#d9b8f0")]
        parts = ['<g class="season-layer" aria-hidden="true">']
        for x, cls, delay, col in points:
            parts.append(f'      <ellipse class="{cls}" style="animation-delay:{delay}" cx="{x}" cy="-8" rx="3.6" ry="2" fill="{col}" opacity="0.75"/>')
        parts.append("    </g>")
        return "\n".join(parts)

    if season_key == "summer":
        points = [(240, "s-rise-1", "0s", "#f5c6dc"), (560, "s-rise-1", "-2.8s", "#38bdf8"), (740, "s-rise-1", "-1.4s", "#6ee7b7")]
        parts = ['<g class="season-layer" aria-hidden="true">']
        for x, cls, delay, col in points:
            parts.append(f'      <circle class="{cls}" style="animation-delay:{delay}" cx="{x}" cy="204" r="2.1" fill="{col}" opacity="0.72"/>')
        parts.append("    </g>")
        return "\n".join(parts)

    points = [(220, "s-fall-1", "0s", "#e98aa6"), (540, "s-fall-2", "-3s", "#f5c6dc"), (760, "s-fall-1", "-1.6s", "#c9a8f0")]
    parts = ['<g class="season-layer" aria-hidden="true">']
    for x, cls, delay, col in points:
        parts.append(f'      <path class="{cls}" style="animation-delay:{delay}" d="M{x} -10 Q{x + 4} -6 {x} -1 Q{x - 4} -6 {x} -10 Z" fill="{col}" opacity="0.75"/>')
    parts.append("    </g>")
    return "\n".join(parts)


def replace_marker(text: str, marker: str, value: str) -> str:
    return re.sub(
        rf"<!-- {marker}_START -->.*?<!-- {marker}_END -->",
        f"<!-- {marker}_START -->{value}<!-- {marker}_END -->",
        text,
        flags=re.DOTALL,
    )


def fetch_json(url: str, headers: dict):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fmt_date_en(iso_str: str) -> str:
    d = (iso_str or "")[:10]
    if len(d) == 10:
        y, m, day = d.split("-")
        return f"{MONTHS_EN[int(m) - 1]} {day}, {y}"
    return "Recent"


def extract_live_activity(events: list, repos: list):
    items = []
    seen = set()
    event_labels = {
        "PushEvent": "Push",
        "CreateEvent": "Created",
        "PullRequestEvent": "PR",
        "ReleaseEvent": "Release",
        "IssuesEvent": "Issue",
        "WatchEvent": "Star",
    }
    for ev in events:
        repo_full = ev.get("repo", {}).get("name", "")
        repo_name = repo_full.split("/")[-1]
        if not repo_name or repo_name == USERNAME or repo_name in seen:
            continue
        etype = event_labels.get(ev.get("type", ""), "Activity")
        date_str = fmt_date_en(ev.get("created_at", ""))
        items.append((repo_name[:26], f"{etype} · {date_str}"))
        seen.add(repo_name)
        if len(items) == 3:
            return items

    for r in repos:
        name = r.get("name", "")
        if not name or name == USERNAME or name in seen:
            continue
        lang = r.get("language") or "Code"
        items.append((name[:26], f"{lang} · {fmt_date_en(r.get('pushed_at', ''))}"))
        seen.add(name)
        if len(items) == 3:
            break
    return items


def save_validated(path: str, content: str):
    ET.fromstring(content)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def update_all(repo_root: str):
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    current_time = now_utc.strftime("%H:%M GMT")
    hour = now_utc.hour
    if 8 <= hour < 18:
        smart_status = "ACTIVE · LABS & WEB DEV"
    elif 18 <= hour < 23:
        smart_status = "SOC STUDY & PROJECTS"
    else:
        smart_status = "OFFLINE · BACK TOMORROW"

    season_key, season_upper, season_short = get_season(now_utc)
    season_svg = build_season_effect_svg(season_key)

    headers = {"User-Agent": "GitHub-Actions-Profile-Automation"}
    token = os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    pub_repos = None
    repos = []
    events = []

    try:
        user = fetch_json(f"https://api.github.com/users/{USERNAME}", headers)
        pub_repos = user.get("public_repos")
        repos = fetch_json(f"https://api.github.com/users/{USERNAME}/repos?sort=pushed&per_page=100", headers)
        events = fetch_json(f"https://api.github.com/users/{USERNAME}/events/public?per_page=30", headers)
    except Exception as e:
        print(f"Skipping GitHub API sync: {e}")

    # 1. cyber-soc-header.svg
    header_path = os.path.join(repo_root, "assets", "cyber-soc-header.svg")
    header_svg = open(header_path, encoding="utf-8").read()
    header_svg = replace_marker(header_svg, "SEASON_EFFECT", season_svg)
    header_svg = replace_marker(header_svg, "SEASON_LABEL", html.escape(season_upper))
    header_svg = replace_marker(header_svg, "CLOCK", current_time)
    if pub_repos is not None:
        header_svg = replace_marker(header_svg, "HERO_STATS", f"{pub_repos} REPOS")
    save_validated(header_path, header_svg)

    # 2. bento-projects-activity.svg
    act_path = os.path.join(repo_root, "assets", "bento-projects-activity.svg")
    act_svg = open(act_path, encoding="utf-8").read()
    act_svg = replace_marker(act_svg, "SMART_STATUS", html.escape(smart_status))
    act_svg = replace_marker(act_svg, "LIVE_CLOCK", current_time)
    act_svg = replace_marker(act_svg, "LIVE_SEASON", html.escape(season_short))
    if pub_repos is not None:
        act_svg = replace_marker(act_svg, "CTA_REPOS", f"{pub_repos} REPOS ↗")
    for idx, (rname, rmeta) in enumerate(extract_live_activity(events, repos), 1):
        act_svg = replace_marker(act_svg, f"ACT_{idx}_NAME", html.escape(rname))
        act_svg = replace_marker(act_svg, f"ACT_{idx}_META", html.escape(rmeta))
    save_validated(act_path, act_svg)

    print(f"SYNC OK | repos={pub_repos} season={season_upper} time={current_time}")


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    update_all(root)
