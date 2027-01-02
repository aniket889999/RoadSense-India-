# RoadSense module workflows

Checked on 2 January 2027 on a throwaway copy of the app, on this Mac, one workflow at a time.
Each workflow has a screen recording in [videos/](videos/).
Captions in the videos were added by the recording script; they are not part of the app.

| # | Module | Result | Input used |
| - | ------ | ------ | ---------- |
| 1 | Plate recognition | Works | Synthetic plate image |
| 2 | Road inspection | Works; misses potholes | Real 27.7 s road video |
| 3 | Drive sessions | Works | The runs from workflow 2 |
| 4 | GPS map | Works | Invented GPS track |
| 5 | Parking, ground level | Works | First 6 s of a real lot clip |
| 5b | Parking, overhead view | Works on one short steady clip | 3 s of drone footage, cropped |
| + | Live camera | Pipeline works; detections are sparse | Road video fed in as a simulated camera |

## 1. Plate recognition ([video](videos/1-plate-recognition.mp4))
Upload a photo → run recognition → read the raw and cleaned text and format checks →
export the annotated image or review JSON. Every reading stays "needs review".
Not shown: accuracy on real car photos, which is still unmeasured.

## 2. Road inspection ([video](videos/2-road-inspection.mp4))
Upload a video → choose Standard, Detailed or Grid → wait for local inference →
play the annotated replay → confirm, reject or revisit each suggestion.
The Grid run took about 100 s and produced 46 review items.
Limit: on the validation set Grid finds 48.0% of labelled potholes (precision 43.7%).
At about 14 s in this video a large pothole is missed.

## 3. Drive sessions ([video](videos/3-drive-sessions.mp4))
Open a session → start another run (earlier reviews are kept) → cancel it →
download the reviewed report (.zip) → delete the cancelled run.

## 4. GPS map ([video](videos/4-gps-map.mp4))
Open a session → Map → add a GPX, NMEA or CSV log → events are placed by video time →
export GeoJSON. The track in the video is invented: no GPS log exists for this footage.
Map tiles come from OpenStreetMap, so the map needs the internet.

## 5. Parking ([video](videos/5-parking.mp4))
Create site and camera → upload a still frame → outline bays → validate, submit and verify → check camera stability → count occupancy on the same clip →
read the capacity estimate. Green = full, red = empty, amber = view blocked, grey = unknown.

Result on the clip: 2 full, 1 empty, 4 blocked by a passing car. This was compared by eye with
the frames; it is not a measured accuracy.

Limits:
- **The default detector is for ground-level cameras.** It found 4 of roughly 500 cars on an
  overhead lot. Overhead views need the separate mode below.
- The camera must be fixed. The app blocks clips where it moved.
- Counts come from recorded clips and are estimates, never live availability.
- An empty bay is not counted as usable until its pavement has been inspected.

## 5b. Parking, overhead view ([video](videos/7-overhead-parking.mp4))
Start the API with `ROADSENSE_PARKING_VIEW=overhead` and the geo-trax weights in `models/`.
The steps are the same. On 12 hand-drawn bays the app reported 7 full and 5 empty, matching the
frame by eye. The setting applies to the whole API, not to one camera. The full drone clip moves
too much for the camera check; only a 3 s steady stretch was used, cropped to one section.

## Extra: live camera ([video](videos/6-live-camera.mp4))
Start camera → inspect frames locally → stop. No recording. Tested only with a simulated
camera; a real camera has not been tried. Some frames with visible potholes get no mark.
