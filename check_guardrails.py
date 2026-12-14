#!/usr/bin/env python3
"""Zero-dependency guardrail checker for fellowship-oss-hub."""

import datetime
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

USERNAME = os.environ.get("GITHUB_ACTOR") or os.environ.get("GH_USERNAME") or "JAYESH-KANDPAL"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
POLICY_PATH = os.path.join(BASE_DIR, "policy.json")
TRACKER_PATH = os.path.join(BASE_DIR, "fellowship-tracker.md")


def load_policy():
    with open(POLICY_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def parse_tracker(today_str):
    tracker_prs_today = 0
    repo_counts = {}
    last_ts = None
    if not os.path.exists(TRACKER_PATH):
        return tracker_prs_today, repo_counts, last_ts

    with open(TRACKER_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line.startswith("|") or line.startswith("| UTC_Timestamp") or line.startswith("|---"):
                continue
            parts = [p.strip() for p in line.strip("|").split("|")]
            if len(parts) < 7:
                continue
            ts_str, date_str, _engine, repo, _issue, pr_url, status = parts[:7]
            if not pr_url or pr_url == "-" or status.upper() == "SKIPPED":
                continue
            try:
                dt = datetime.datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=datetime.timezone.utc)
                if last_ts is None or dt > last_ts:
                    last_ts = dt
            except ValueError:
                pass
            if date_str == today_str:
                tracker_prs_today += 1
                repo_counts[repo] = repo_counts.get(repo, 0) + 1
    return tracker_prs_today, repo_counts, last_ts


def github_get(url, token):
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "fellowship-oss-hub-guardrails")
    req.add_header("Accept", "application/vnd.github+json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    policy = load_policy()
    max_total = int(policy.get("max_daily_prs_total", 6))
    max_per_repo = int(policy.get("max_daily_prs_per_repo", 2))
    min_minutes = int(policy.get("min_minutes_between_prs", 90))
    target_repos = policy.get("target_repos", [])

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    today_str = now_utc.strftime("%Y-%m-%d")
    token = os.environ.get("GH_PAT") or os.environ.get("GITHUB_TOKEN") or ""

    tracker_total, tracker_repos, last_ts = parse_tracker(today_str)

    # Query GitHub Search API for PRs created today by USERNAME
    q_today = urllib.parse.quote(f"is:pr author:{USERNAME} created:>={today_str}T00:00:00Z")
    today_data = github_get(f"https://api.github.com/search/issues?q={q_today}&per_page=100", token)
    api_items = today_data.get("items", [])
    api_total = int(today_data.get("total_count", len(api_items)))

    repo_counts = dict(tracker_repos)
    for item in api_items:
        repo_url = item.get("repository_url", "")
        if "/repos/" in repo_url:
            repo_name = repo_url.split("/repos/", 1)[1]
            repo_counts[repo_name] = max(repo_counts.get(repo_name, 0), 0)

    # Recompute per-repo counts accurately from API + tracker max
    api_repo_counts = {}
    for item in api_items:
        repo_url = item.get("repository_url", "")
        if "/repos/" in repo_url:
            repo_name = repo_url.split("/repos/", 1)[1]
            api_repo_counts[repo_name] = api_repo_counts.get(repo_name, 0) + 1

    for r in target_repos:
        repo_counts[r] = max(api_repo_counts.get(r, 0), tracker_repos.get(r, 0))

    total_prs_today = max(api_total, tracker_total)

    # Query latest PR overall by USERNAME to enforce min_minutes_between_prs
    q_latest = urllib.parse.quote(f"is:pr author:{USERNAME}")
    latest_data = github_get(
        f"https://api.github.com/search/issues?q={q_latest}&sort=created&order=desc&per_page=1",
        token,
    )
    latest_items = latest_data.get("items", [])
    if latest_items:
        created_at = latest_items[0].get("created_at")
        if created_at:
            api_last = datetime.datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            if last_ts is None or api_last > last_ts:
                last_ts = api_last

    if total_prs_today >= max_total:
        print(f"BLOCKED: Daily PR cap reached ({total_prs_today}/{max_total}).")
        sys.exit(1)

    if last_ts is not None:
        elapsed_min = (now_utc - last_ts).total_seconds() / 60.0
        if elapsed_min < min_minutes:
            print(f"BLOCKED: Only {elapsed_min:.1f}m elapsed since last PR (need >= {min_minutes}m).")
            sys.exit(1)

    eligible_repos = [r for r in target_repos if repo_counts.get(r, 0) < max_per_repo]
    if not eligible_repos:
        print(f"BLOCKED: All target repos reached max_daily_prs_per_repo ({max_per_repo}).")
        sys.exit(1)

    print(f"SAFE_TO_PROCEED | total_today={total_prs_today}/{max_total} | eligible_repos={','.join(eligible_repos)}")
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as e:
        print(f"BLOCKED: GitHub API error {e.code}: {e.reason}")
        sys.exit(1)
    except Exception as exc:
        print(f"BLOCKED: Guardrail check failed: {exc}")
        sys.exit(1)