"""Give each tracker its own ID sequence.

Ultralytics keeps one ID counter for the whole process and restarts it whenever any BYTETracker is built,
so a second session (or a reset) would hand out IDs already in use.
"""

import itertools

from ultralytics.trackers.byte_tracker import STrack


def isolated_track_class(counter: "itertools.count") -> type:
    class _SessionTrack(STrack):
        next_id = staticmethod(lambda: next(counter))

    return _SessionTrack
