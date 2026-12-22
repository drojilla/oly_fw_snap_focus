"""Offline presentation and independent preference format for the Snap UI."""

from dataclasses import dataclass

from snap_focus_calibration import PRESETS_MM

DEFAULT_DISTANCE_MM = 2000
PREFERENCE_VERSION = 1


@dataclass(frozen=True)
class SnapDisplay:
    label: str
    status: str
    confirmed: bool
    notice: str | None = None


def _supported_distance(distance_mm):
    return distance_mm is None or (type(distance_mm) is int and distance_mm in PRESETS_MM)


def encode_preference(distance_mm):
    """Create a dedicated preference record containing only the selected distance."""
    if not _supported_distance(distance_mm):
        raise ValueError("Unknown Snap Focus preset")
    return {"version": PREFERENCE_VERSION, "distance_mm": distance_mm}


def restore_distance(record):
    """Restore only a valid preference from the dedicated Snap store."""
    if (isinstance(record, dict) and set(record) == {"version", "distance_mm"}
            and type(record["version"]) is int and record["version"] == PREFERENCE_VERSION
            and _supported_distance(record["distance_mm"])):
        return record["distance_mm"]
    return DEFAULT_DISTANCE_MM


_STATUS_LABELS = {
    "unsupported": "Lens not supported",
    "touch_shutter": "Turn off touch shutter",
    "focus_bracketing": "Turn off focus bracketing",
    "pending": "Focusing",
    "ready": "Ready",
    "unavailable": "Unavailable",
    "transfer_error": "Focus error",
    "timeout": "Timed out",
    "out_of_tolerance": "Out of tolerance",
}


def display_snap(distance_mm, controller_state, *, notice=None, source=None):
    """Project a controller state to the shared LCD and EVF indicator."""
    if controller_state == "off":
        return None
    if not _supported_distance(distance_mm):
        raise ValueError("Unknown Snap Focus preset")
    distance = "∞" if distance_mm is None else f"{distance_mm / 1000:.1f} m"
    status = _STATUS_LABELS.get(controller_state, "Unavailable")
    tag = "SNAP TEST" if source == "SD" else "SNAP"
    return SnapDisplay(f"{tag} {distance}", status, controller_state == "ready",
                       notice if controller_state in ("pending", "ready") else None)
