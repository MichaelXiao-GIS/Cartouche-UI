"""Diagnostics shared by the plugin modules: a small in-memory ring buffer.

tools/qgis_snapshot.py reads BUFFER to report what Cartouche did; nothing is
written to disk by the plugin itself.
"""

import collections

BUFFER = collections.deque(maxlen=300)
TRACE_EVENTS = False  # set True (from the harness) to trace title-row mouse events


def note(message: str):
    BUFFER.append(message)
