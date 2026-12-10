#!/usr/bin/env python3
"""Generate the PR (all states) and original-project tables, inject them into README.md."""

import json
import os
import re
import sys
import urllib.parse
import urllib.request

USER = "lianghua1"
README = "README.md"
CONTRIB_START = "<!-- CONTRIBUTIONS:START -->"
CONTRIB_END = "<!-- CONTRIBUTIONS:END -->"
PROJECT_START = "<!-- PROJECTS:START -->"
PROJECT_END = "<!-- PROJECTS:END -->"
TIMEOUT = 30

# Curated descriptions override raw PR titles for known entries.
OVERRIDES = {
    "https://github.com/NHagar/substack_api/pull/24": "修复 publication search 响应解析，discovery search 改用鉴权",
    "https://github.com/boyang-hu/website-rebuild-skill/pull/2": "修复 Windows 原生下 ESM 绝对路径导入与 npx spawn",
}

# Curated descriptions for known projects; new repos fall back to their GitHub description.
PROJECT_OVERRIDES = {
    "coinglass-rootdata-": "Coinglass 与 RootData 逆向工作流，给人看的实战说明 + 给 AI 吃的结构化任务流",
    "walletguard": "只读自检 AI Agent 链路的中转站与中间人注入风险，不读密钥、不传数据 · PowerShell",
    "emotion-fetchers": "币安广场、OKX Orbit 与 X 的社交情绪抓取，无 Playwright 依赖 · Python",
}


def api_get(url, token):
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "profile-updater",
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.load(resp)


def fetch_prs(token):
    query = urllib.parse.quote(f"author:{USER} type:pr")
    url = f"https://api.github.com/search/issues?q={query}&per_page=100&sort=created&order=desc"
    data = api_get(url, token)
    items = data.get("items", [])
    if data.get("total_count", 0) > 100:
        print("WARNING: more than 100 PRs, only first 100 shown", file=sys.stderr)
    return items


def fetch_public_repo_count(token):
    url = f"https://api.github.com/users/{USER}"
    data = api_get(url, token)
    return data.get("public_repos", 0)


def fetch_original_repos(token):
    repos = []
    page = 1
    while True:
        url = f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&page={page}"
        batch = api_get(url, token)
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return [r for r in repos if not r.get("fork") and r["name"] != USER]


def short_title(title):
    return re.sub(r"^(fix|feat|docs|chore|refactor|perf|test)(\([^)]*\))?:\s*", "", title, flags=re.I)


def pr_status(item):
    if (item.get("pull_request") or {}).get("merged_at"):
        return "✅ 已合并"
    if item.get("state") == "open":
        return "🟡 进行中"
    return "❌ 已关闭"


def build_contrib_table(items):
    rows = ["| 项目 | 贡献 | 状态 |", "| :--- | :--- | :--- |"]
    for item in items:
        repo = "/".join(item["repository_url"].rstrip("/").split("/")[-2:])
        url = item["html_url"]
        desc = OVERRIDES.get(url) or short_title(item["title"])
        rows.append(f"| **[`{repo}`]({url})** | {desc} | {pr_status(item)} |")
    if len(rows) == 2:
        rows.append("| 暂无 PR | — | — |")
    return "\n".join(rows)


def build_project_table(repos):
    rows = ["| 项目 | 说明 |", "| :--- | :--- |"]
    for repo in sorted(repos, key=lambda r: r.get("stargazers_count", 0), reverse=True):
        name = repo["name"]
        url = repo["html_url"]
        desc = PROJECT_OVERRIDES.get(name) or (repo.get("description") or "暂无描述").replace("|", "\\|")
        stars = repo.get("stargazers_count", 0)
        star = f" ⭐ {stars}" if stars else ""
        rows.append(f"| **[`{name}`]({url})**{star} | {desc} |")
    if len(rows) == 2:
        rows.append("| 暂无原创项目 | — |")
    return "\n".join(rows)


def replace_block(content, start, end, table):
    pattern = re.compile(re.escape(start) + r"\n.*?\n" + re.escape(end), re.S)
    if not pattern.search(content):
        raise RuntimeError(f"markers not found in {README}: {start} ... {end}")
    return pattern.sub(lambda m: f"{start}\n{table}\n{end}", content, count=1)


def main():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN environment variable is required")

    prs = fetch_prs(token)
    # 只展示进行中和已合并的 PR，已关闭未合并的不展示。
    prs = [p for p in prs if (p.get("pull_request") or {}).get("merged_at") or p.get("state") == "open"]
    prs.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    contrib_table = build_contrib_table(prs)

    repos = fetch_original_repos(token)
    project_table = build_project_table(repos)

    with open(README, "r", encoding="utf-8") as f:
        content = f.read()
    updated = replace_block(content, CONTRIB_START, CONTRIB_END, contrib_table)
    updated = replace_block(updated, PROJECT_START, PROJECT_END, project_table)

    # Keep the static repos badge in sync with the real public repo count.
    count = fetch_public_repo_count(token)
    updated = re.sub(
        r"(img\.shields\.io/badge/repos-)\d+(-blue\?style=for-the-badge)",
        lambda m: f"{m.group(1)}{count}{m.group(2)}",
        updated,
        count=1,
    )

    if updated == content:
        print("No changes to README.")
        return
    with open(README, "w", encoding="utf-8", newline="\n") as f:
        f.write(updated)
    print(f"README updated: {len(prs)} PRs, {len(repos)} original repos.")


if __name__ == "__main__":
    main()
