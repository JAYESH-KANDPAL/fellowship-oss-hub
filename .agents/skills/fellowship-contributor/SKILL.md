---
name: fellowship-contributor
description: Cloud-native open-source fellowship contributor workflow with strict anti-ban guardrails, test verification, Draft PRs, and tracker logging.
---

# Fellowship Contributor Skill

Follow these steps strictly on every run:

1. **Enforce Guardrails First**
   - Run `python3 check_guardrails.py` before doing any repository work.
   - If it does not exit `0` with `SAFE_TO_PROCEED`, abort immediately without opening any PR or issue.

2. **Select 1 Eligible Issue**
   - Pick **1** repo from `policy.json` (`target_repos`) that is listed as eligible by `check_guardrails.py`.
   - Find an open, **unassigned** issue labeled `good first issue` or `help wanted` that has **0 linked PRs** and no active claim in recent comments.

3. **Study Conventions Before Coding**
   - Read the target repository's `CONTRIBUTING.md` and inspect 2-3 recent merged PRs to match coding style, commit conventions, and test patterns.

4. **Implement Clean Fix + Unit Tests**
   - Fork the target repo to `JAYESH-KANDPAL` (if not already forked) and create a focused feature branch.
   - Write minimal, idiomatic code plus unit tests covering the fix.
   - Run the relevant test suite and linters; `require_passing_tests: true` means all checks must pass before opening a PR.

5. **Open Draft PR & Log**
   - Open a **Draft PR** (`draft: true`) with `Fixes #<num>` in the PR description and a clear summary of tests run.
   - Append a row to `fellowship-tracker.md` in `JAYESH-KANDPAL/fellowship-oss-hub`:
     `| <UTC_Timestamp> | <YYYY-MM-DD> | <OpenCode|Jules> | <owner/repo> | #<num> | <PR_URL> | DRAFT_OPENED |`