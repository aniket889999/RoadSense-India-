# A1: why CI fails

Source: [CI run 47627339392](https://github.com/aniket889999/RoadSense-India-/actions/runs/47627339392)
on `main` at `2a00cd4`: 16 failed, 554 passed, 2 skipped. The log was read; nothing was re-run.

| Tests | Cause | Fix | Who | State |
| --- | --- | --- | --- | --- |
| 3 invalid-image tests (2 pipeline, 1 API) | `pi_heif` is not in the requirements. Ultralytics imports it when PIL cannot identify an image, so a clean install errors on a bad upload | Record `pi-heif==1.4.0` | Claude Code | Committed |
| 3 tracker tests | The owner's `.venv` has a hand-edited `ultralytics/trackers/byte_tracker.py` that accepts `frame_rate`. Published 8.4.124 takes only `args` | Use the published signature | Claude Code | Committed |
| 4 validation tests (3 root, 1 API) | Follow-on from the tracker error: the job fails, so the manifest is 404. They use a fake detector | Same fix | Claude Code | Expected to pass; CI must confirm |
| 2 vehicle detector tests | `models/yolov8n.pt` is not in CI | Skip with the missing path | Claude Code | Committed |
| 1 API constructor test | `test_bytetrack_fps_and_incompatible_constructor_fail_closed` requires the patched behaviour | See request R1 | Codex | Open |
| 1 API job test | `test_occupancy_job_lifecycle_when_gate_allowed` needs `models/yolov8n.pt` | See request R2 | Codex, or Claude Code after C2 | Open |
| 2 API health tests | `test_health_ready`, `test_health_system` need the pothole model | See request R2 | Codex, or Claude Code after C2 | Open |

## Requests

- **R1** (`services/api/tests/test_parking_publication_transactional.py`): remove the
  `frame_rate` attribute assertion, and expect `match="Incompatible BYTETracker constructor"`.
  The test still checks that a constructor `TypeError` fails closed.
- **R2** (root `conftest.py`, on loan to C2): add the three asset-dependent API tests to
  `LOCAL_ASSET_TESTS`, and raise the CI skip limit from 4 to 7.

## Also found

- ByteTrack never used the video frame rate, even with the local edit: `max_frames_lost` is
  `args.track_buffer`. The buffer counts processed frames, not seconds. Behaviour is unchanged by
  this fix; changing it is a separate decision for the parking policy (A2).
- The local edit is invisible to version checks. Other environments should be built from the
  requirements, and the edited `.venv` should not be copied.

## Migration tests used the application database (found reviewing PR 15, 31 December)

`alembic/env.py` takes its database from `settings.DATABASE_URL`. Two tests in `tests/` set a
temporary URL on the Alembic `Config`, which was ignored, so each run downgraded the application
database one revision and upgraded it again. Both tests now set the setting and check that their
own file was migrated. Fixed on `claude/a1-ci-fixes`; **not pushed**. Until a branch contains this
fix or C2, do not run the full test suite against real data.
