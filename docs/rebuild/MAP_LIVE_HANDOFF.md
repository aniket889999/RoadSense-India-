# Map and live camera: handoff to Codex (2 January 2027)

The owner assigned spatial map and live camera work to Claude Code. Branch `claude/map-live-integration`,
on top of `codex/c0-road-loader` (`cfedf68`). Please do not edit the map or live files in parallel.

## Changed
- `video_processor.py`: events created by processing are placed on the session's GPS track.
- `routers/sessions.py`: a rerun copies the track to the new session.
- `tests/test_gps_processing.py`: both cases, with a synthetic clip, invented track and fake model.

## Checked in a sandboxed copy
- API tests: 108 passed, 3 failed. The same 3 fail on `cfedf68` (model files absent from the copy).
- Live camera (yours, unchanged): real pothole model on a drawn frame, HTTP 200, no detections; about 13 s
  for the first frame, then 0.06 s. Browser flow with a canvas in place of the camera: start, analyse, stop
  (track ended).
- Map: invented track and one hand-inserted test event drawn correctly.

## Not checked
A physical camera, pothole footage, a genuine GPS log, camera permission prompts.

## Found, not fixed
1. `model_metadata.run_directory` is pinned to the main folder's absolute path, so the road model cannot
   load from any other clone, worktree or server. Affects C10. The test used an in-memory override.
2. `@next/swc-darwin-arm64` has no `.node` file in the main folder's `apps/web/node_modules`.
3. In a narrow window the sidebar does not collapse and the content is squeezed.
