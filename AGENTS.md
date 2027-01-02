# RoadSense India: instructions for coding agents

Project: **RoadSense India — Selective Indian Number Plate Recognition with Human-in-the-Loop Verification**

Read before any change: `docs/rebuild/00_REBUILD_PLAN.md`, `01_WORK_SPLIT.md`,
`04_BASELINE_FINDINGS.md`. For ANPR or data work, also read `02_ML_PLAN.md`. Edit only files you own.

- Start no task until the owner has approved it and its dependencies are merged.
- Do not run API tests on the owner's machine until test isolation (task C2) is merged; some
  tests write to the real database.
- Do not install into or upgrade the existing `.venv`.
- Do not run inference on, or open, the ANPR held-out split, the calibration set or the
  challenging-condition set without the owner's approval.
- Never `git reset --hard`, `git clean`, or drop stashes.
- Stage and commit by named path only. Never `git add .`, `git add -A` or `git commit -a`: unrelated
  entries are already staged.
- Never commit images, plate text, datasets, weights, databases or `.env` values.
- Do not start the API casually: startup reconciliation changes stored jobs and staging files.
- Never delete or overwrite human review decisions. Back up before any migration of real data.
- Keep automatic plate acceptance off by default. Only the owner may enable it, after independent evidence.
- Never invent owner information, GPS, occupancy, damage severity, accuracy or registry results.
- The application is for localhost only.
- State what you verified and what you did not.
