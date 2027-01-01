#!/usr/bin/env python3
"""Generate self-hosted Tokyo Night SVG GitHub stat cards (public non-fork repos only)."""

from __future__ import annotations

import html
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

USERNAME = os.environ.get("GITHUB_REPOSITORY_OWNER", "sedsujim")
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
OUT_DIR = Path("assets")

# Tokyo Night palette
BG = "#0d1117"
BORDER = "#30363d"
TITLE = "#7aa2f7"
LABEL = "#a9b1d6"
VALUE = "#c0caf5"
MUTED = "#565f89"
ACCENT = "#7dcfff"

LANG_COLORS = {
    "C": "#555555",
    "C++": "#f34b7d",
    "C#": "#178600",
    "CSS": "#563d7c",
    "HTML": "#e34c26",
    "Java": "#b07219",
    "JavaScript": "#f1e05a",
    "Lua": "#000080",
    "PowerShell": "#012456",
    "Python": "#3572A5",
    "Rust": "#dea584",
    "Shell": "#89e051",
    "TypeScript": "#3178c6",
    "Makefile": "#427819",
    "CMake": "#DA3434",
}


def api_get(url: str) -> object:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-readme-stats",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_public_non_fork_repos(username: str) -> list[dict]:
    repos: list[dict] = []
    page = 1
    while True:
        url = (
            f"https://api.github.com/users/{urllib.parse.quote(username)}/repos"
            f"?per_page=100&type=owner&page={page}"
        )
        batch = api_get(url)
        if not isinstance(batch, list) or not batch:
            break
        for repo in batch:
            if not repo.get("private") and not repo.get("fork"):
                repos.append(repo)
        if len(batch) < 100:
            break
        page += 1
    return repos


def fetch_search_total(query: str) -> int | None:
    try:
        url = f"https://api.github.com/search/issues?q={urllib.parse.quote(query)}&per_page=1"
        data = api_get(url)
        if isinstance(data, dict) and isinstance(data.get("total_count"), int):
            return data["total_count"]
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None
    return None


def fmt_int(num: int) -> str:
    return f"{num:,}"


def render_stats_svg(
    username: str,
    total_stars: int,
    public_repos: int,
    total_forks: int,
    followers: int,
    public_prs: int | None,
    updated_label: str,
) -> str:
    rows = [
        ("Total Stars", fmt_int(total_stars), "#e0af68"),
        ("Public Repos", fmt_int(public_repos), "#7aa2f7"),
        ("Total Forks", fmt_int(total_forks), "#9ece6a"),
        ("Followers", fmt_int(followers), "#bb9af7"),
    ]
    if public_prs is not None:
        rows.append(("Public PRs", fmt_int(public_prs), "#7dcfff"))

    row_svg = []
    start_y = 62
    step_y = 22 if len(rows) <= 4 else 20
    for idx, (label, val, dot) in enumerate(rows):
        y = start_y + idx * step_y
        row_svg.append(
            f'  <circle cx="28" cy="{y - 4}" r="3.5" fill="{dot}" />\n'
            f'  <text x="40" y="{y}" class="label">{html.escape(label)}</text>\n'
            f'  <text x="275" y="{y}" class="value" text-anchor="end">{html.escape(val)}</text>'
        )

    # Decorative ring on the right showing public repo badge
    ring_svg = (
        f'  <circle cx="336" cy="92" r="32" fill="none" stroke="#1f2335" stroke-width="6" />\n'
        f'  <circle cx="336" cy="92" r="32" fill="none" stroke="{ACCENT}" stroke-width="6" '
        f'stroke-dasharray="150 51" stroke-linecap="round" transform="rotate(-90 336 92)" />\n'
        f'  <text x="336" y="90" class="ring-num" text-anchor="middle">{fmt_int(total_stars)}</text>\n'
        f'  <text x="336" y="106" class="ring-sub" text-anchor="middle">stars</text>'
    )

    title = html.escape(f"{username}'s GitHub Stats")
    updated = html.escape(f"Updated {updated_label} · public repos only")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="170" viewBox="0 0 400 170" role="img" aria-label="{title}">
  <style>
    .title {{ font: 700 15px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; fill: {TITLE}; }}
    .label {{ font: 500 12.5px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; fill: {LABEL}; }}
    .value {{ font: 700 12.5px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; fill: {VALUE}; }}
    .ring-num {{ font: 700 17px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; fill: {VALUE}; }}
    .ring-sub {{ font: 500 10px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; fill: {MUTED}; }}
    .footer {{ font: 400 9.5px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; fill: {MUTED}; }}
  </style>
  <rect x="0.5" y="0.5" width="399" height="169" rx="10" fill="{BG}" stroke="{BORDER}" />
  <text x="24" y="34" class="title">{title}</text>
{chr(10).join(row_svg)}
{ring_svg}
  <text x="24" y="156" class="footer">{updated}</text>
</svg>
"""


def render_langs_svg(top_langs: list[tuple[str, float]], updated_label: str) -> str:
    bar_x, bar_y, bar_w, bar_h = 24, 52, 352, 10
    bar_segments = []
    cur_x = float(bar_x)
    for i, (name, pct) in enumerate(top_langs):
        seg_w = (bar_x + bar_w) - cur_x if i == len(top_langs) - 1 else bar_w * (pct / 100.0)
        if seg_w <= 0:
            continue
        color = LANG_COLORS.get(name, "#7aa2f7")
        bar_segments.append(
            f'    <rect x="{cur_x:.2f}" y="{bar_y}" width="{seg_w:.2f}" height="{bar_h}" fill="{color}" />'
        )
        cur_x += seg_w

    legend_items = []
    for idx, (name, pct) in enumerate(top_langs):
        col = idx % 2
        row = idx // 2
        lx = 24 + col * 184
        ly = 86 + row * 22
        color = LANG_COLORS.get(name, "#7aa2f7")
        safe_name = html.escape(name)
        legend_items.append(
            f'  <circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{color}" />\n'
            f'  <text x="{lx + 16}" y="{ly}" class="lang">{safe_name} '
            f'<tspan class="pct">{pct:.1f}%</tspan></text>'
        )

    updated = html.escape(f"Updated {updated_label} · public non-fork repos")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="170" viewBox="0 0 400 170" role="img" aria-label="Top Languages">
  <defs>
    <clipPath id="bar-clip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" />
    </clipPath>
  </defs>
  <style>
    .title {{ font: 700 15px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; fill: {TITLE}; }}
    .lang {{ font: 500 12px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; fill: {LABEL}; }}
    .pct {{ font: 600 12px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; fill: {VALUE}; }}
    .footer {{ font: 400 9.5px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; fill: {MUTED}; }}
  </style>
  <rect x="0.5" y="0.5" width="399" height="169" rx="10" fill="{BG}" stroke="{BORDER}" />
  <text x="24" y="34" class="title">Top Languages</text>
  <g clip-path="url(#bar-clip)">
{chr(10).join(bar_segments)}
  </g>
{chr(10).join(legend_items)}
  <text x="24" y="156" class="footer">{updated}</text>
</svg>
"""


def main() -> None:
    user = api_get(f"https://api.github.com/users/{urllib.parse.quote(USERNAME)}")
    if not isinstance(user, dict):
        raise RuntimeError("Unexpected response from GitHub /users endpoint")

    repos = fetch_public_non_fork_repos(USERNAME)
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in repos)
    total_forks = sum(int(r.get("forks_count", 0)) for r in repos)
    public_repos = len(repos)
    followers = int(user.get("followers", 0))
    public_prs = fetch_search_total(f"author:{USERNAME} type:pr is:public")

    lang_bytes: dict[str, int] = {}
    for repo in repos:
        owner = repo.get("owner", {}).get("login", USERNAME)
        name = repo.get("name")
        if not name:
            continue
        url = (
            f"https://api.github.com/repos/{urllib.parse.quote(owner)}"
            f"/{urllib.parse.quote(name)}/languages"
        )
        try:
            data = api_get(url)
        except (urllib.error.URLError, TimeoutError, ValueError):
            continue
        if isinstance(data, dict):
            for lang, count in data.items():
                if isinstance(count, int) and count > 0:
                    lang_bytes[lang] = lang_bytes.get(lang, 0) + count

    sorted_langs = sorted(lang_bytes.items(), key=lambda item: item[1], reverse=True)[:6]
    total_bytes = sum(count for _, count in sorted_langs)
    top_langs = (
        [(name, (count / total_bytes) * 100.0) for name, count in sorted_langs]
        if total_bytes > 0
        else [("No data", 100.0)]
    )

    updated_label = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "stats.svg").write_text(
        render_stats_svg(USERNAME, total_stars, public_repos, total_forks, followers, public_prs, updated_label),
        encoding="utf-8",
    )
    (OUT_DIR / "langs.svg").write_text(
        render_langs_svg(top_langs, updated_label),
        encoding="utf-8",
    )
    print(
        f"Generated assets/stats.svg & assets/langs.svg for {USERNAME}: "
        f"{public_repos} public non-fork repos, {total_stars} stars, {len(top_langs)} top langs"
    )


if __name__ == "__main__":
    main()
