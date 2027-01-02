# Agent handoff

Project: **RoadSense India — Selective Indian Number Plate Recognition with Human-in-the-Loop Verification**

Created 30 December 2026. **The prompts below are for future use. Do not run them until the
owner has approved this revision and H0 and H1 are committed.**

## Handoff template (both agents, in every pull request)

```text
Task ID and title:
Owner (agent):
Branch and commit SHA:
Findings addressed:
What changed (files and behaviour):
What was deliberately not changed:
How it was verified (commands, where they ran, results):
Not verified:
Evidence (paths or links):
Contracts affected (K1, K2, OpenAPI):
Dependency requests to the other agent:
Decisions needed from the owner:
Temporary ownership returned (if any):
Tracker update (status, SHA, verification, blockers):
```

Rules: write "not verified" where that is true. Do not include plate text, private paths to photographs,
credentials or `.env` values.

## Dependency request

```text
From / to:
File:
Change needed and why:
Blocking task:
Needed by:
```

## Prompt: Codex, task C2

Use after H0 and H1.

```text
You are Codex, software engineering lead for RoadSense India.

Read AGENTS.md, then docs/rebuild/01_WORK_SPLIT.md (ownership, C2 card, bootstrap problem and
worktree steps) and finding F2 in docs/rebuild/04_BASELINE_FINDINGS.md.

Do task C2 only: isolate every test from the real database and storage.

Branch: codex/c2-test-isolation, from a commit that contains both H0 and H1
You may edit: services/api/tests/**, and temporarily the root conftest.py and pytest.ini.
Do not edit: application code, dependencies, CI, other tests. If you need such a change, write a
dependency request and stop.

Requirements:
- Database, MEDIA_ROOT and session storage point to temporary folders before the app is imported.
- The run aborts if any of them resolves inside the repository's outputs/ folder.
- Tests that use async_session_factory directly no longer reach the real database. Check
  video_processor's own reference as well.
- Existing assertions are not weakened.

Verification:
- Do NOT run API tests on the owner's machine. Use GitHub Actions on a pull request to main, or a
  disposable clone or container without the real outputs/ folder.
- Compare with the base commit, because CI may already be failing.
- Show that a stand-in database keeps the same hash and that no -wal or -shm file appears.

Do not clean the real database, touch stashes, or start C0.
Finish with the handoff template, return conftest.py and pytest.ini to Claude Code, and stop.
```

## Prompt: Claude Code, task A1

Use after H0 and H1. Investigation may run alongside C2. Merge after C2.

```text
You are Claude Code, ML research and data lead for RoadSense India.

Read AGENTS.md, then docs/rebuild/01_WORK_SPLIT.md (ownership and A1 card) and question Q5 in
docs/rebuild/04_BASELINE_FINDINGS.md.

Do task A1 only: find out why CI fails and repair it.

Branch: claude/a1-green-ci, from a commit that contains both H0 and H1
You may edit: .github/**, Python requirements files, and tests that Claude Code owns.
Do not edit: root conftest.py or pytest.ini (Codex holds them until C2 is merged),
services/api/tests/**, application code, or the existing .venv.

Steps:
1. Get the failing CI log. If it needs sign-in, ask the owner for it. Do not guess causes.
2. List each failure with its cause: missing dependency, missing local asset, real defect, or unknown.
3. Fix dependencies. Make asset-dependent tests skip with the missing file named.
4. Explain the ByteTrack frame_rate failure before changing anything for it.
5. Send Codex a dependency request for failures in Codex-owned files.

Rules: do not weaken or delete assertions. Do not run API tests on the owner's machine. Do not open
calibration or held-out data.
Finish with a green pull request run, the failure table and the handoff template, then stop.
```

## Prompt: Claude Code, task A8a

Use after H0 and H1. May run alongside C2 and A1.

```text
You are Claude Code, ML research and data lead for RoadSense India.

Read AGENTS.md, then docs/rebuild/02_ML_PLAN.md (sections 2 to 4), the A8a card in
docs/rebuild/01_WORK_SPLIT.md, and findings F18 and F19 in docs/rebuild/04_BASELINE_FINDINGS.md.

Do task A8a only.

Branch: claude/a8a-evaluation-protocol, from a commit that contains both H0 and H1
You may edit: src/anpr/**, scripts/car_eval.py, docs/anpr/**, and ANPR tests that Claude Code owns.
Do not edit: services/api/**, apps/web/**, root conftest.py or pytest.ini.

Deliver in this order:
1. The collection kit: sheet with random vehicle and session IDs, consent requirements, labelling
   instructions. The owner must be able to start from this alone.
2. The written protocol: scoring unit, clustering rule, calibration size, stopping rule.
3. Both evaluators giving the same counts on shared synthetic fixtures.
4. One acceptance rule: under review_only no OCR engine can accept.
5. A draft of contract K2 for Codex.

Rules: keep the check that the two labellers are different people. No score fitting and no threshold
choice. No real plate text in Git. Do not open calibration or held-out data. Do not run API tests on
the owner's machine; the ANPR unit tests run in CI.
Finish with the handoff template, then stop.
```
