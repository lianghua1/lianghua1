#!/usr/bin/env python3
"""Generate the merged-PR contribution table and inject it into README.md."""

import json
import os
import re
import sys
import urllib.parse
import urllib.request

USER = "lianghua1"
README = "README.md"
START = "<!-- CONTRIBUTIONS:START -->"
END = "<!-- CONTRIBUTIONS:END -->"
TIMEOUT = 30

# Curated descriptions override raw PR titles for known entries.
OVERRIDES = {
    "https://github.com/NHagar/substack_api/pull/24": "修复 publication search 响应解析，discovery search 改用鉴权",
    "https://github.com/boyang-hu/website-rebuild-skill/pull/2": "修复 Windows 原生下 ESM 绝对路径导入与 npx spawn",
}


def api_get(url, token):
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "profile-contributions-updater",
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.load(resp)


def fetch_merged_prs(token):
    query = urllib.parse.quote(f"author:{USER} type:pr is:merged")
    url = f"https://api.github.com/search/issues?q={query}&per_page=100"
    data = api_get(url, token)
    items = data.get("items", [])
    if data.get("total_count", 0) > 100:
        print("WARNING: more than 100 merged PRs, only first 100 shown", file=sys.stderr)
    return items


def short_title(title):
    # Strip conventional-commit prefixes like "fix:", "feat(scope):", "docs:".
    return re.sub(r"^(fix|feat|docs|chore|refactor|perf|test)(\([^)]*\))?:\s*", "", title, flags=re.I)


def build_table(items):
    rows = ["| 项目 | 贡献 |", "| :--- | :--- |"]
    for item in items:
        repo = "/".join(item["repository_url"].rstrip("/").split("/")[-2:])
        url = item["html_url"]
        desc = OVERRIDES.get(url) or short_title(item["title"])
        rows.append(f"| **[{repo}]({url})** | {desc} |")
    if len(rows) == 2:
        rows.append("| 暂无已合并的 PR | — |")
    return "\n".join(rows)


def update_readme(table):
    with open(README, "r", encoding="utf-8") as f:
        content = f.read()
    pattern = re.compile(re.escape(START) + r"\n.*?\n" + re.escape(END), re.S)
    if not pattern.search(content):
        raise RuntimeError(f"markers not found in {README}: {START} ... {END}")
    updated = pattern.sub(lambda m: f"{START}\n{table}\n{END}", content, count=1)
    if updated == content:
        print("No changes to README.")
        return False
    with open(README, "w", encoding="utf-8", newline="\n") as f:
        f.write(updated)
    print("README updated with", len(table.splitlines()) - 2, "merged PRs.")
    return True


def main():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN environment variable is required")
    items = fetch_merged_prs(token)
    items.sort(
        key=lambda x: (x.get("pull_request") or {}).get("merged_at") or x.get("updated_at", ""),
        reverse=True,
    )
    update_readme(build_table(items))


if __name__ == "__main__":
    main()
