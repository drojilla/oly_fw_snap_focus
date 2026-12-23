"""Qualify measured presets without supplying guessed lens positions."""
from dataclasses import dataclass
from statistics import median

NOMINAL_ID = "synthetic-17mm-f1.8"
PRESETS_MM = (300, 500, 1000, 2000, 3000, 5000, None)

# SF-005 "What can trigger a ring event": around 100, the modelled stock
# callback ignores 99..101 and dispatches at 98 and 102. Use that single
# pulse step as an offline floor. Optical repeatability is still unknown.
MIN_TOLERANCE = 1


def effective_tolerance(requested, observed_deviation):
    """Combine validated pulse limits without changing the calibration evidence."""
    return max(MIN_TOLERANCE, min(requested, observed_deviation))


def valid_pulse_window(pulse, stored):
    """Check a present row before a caller can narrow its acceptance window."""
    if type(pulse) is not int or type(stored) is not int or not 0 <= stored <= 0xFFFF:
        return False
    radius = effective_tolerance(0xFFFF, stored)
    return radius <= pulse <= 0xFFFF - radius


def valid_preset(value):
    return value is None or (type(value) is int and value in PRESETS_MM)


def valid_identity(value):
    return isinstance(value, str) and bool(value.strip())


@dataclass(frozen=True)
class Observation:
    lens_id: str
    preset_mm: int | None
    approach: str
    pulse: int
    optically_verified: bool


@dataclass(frozen=True)
class Calibration:
    lens_id: str
    preset_mm: int | None
    nominal_pulse: int
    observed_deviation: int


@dataclass(frozen=True)
class LensProfile:
    """One verified model identity. A nominal fixture may omit a measured minimum."""
    lens_id: str
    rows: tuple[Calibration, ...]
    minimum_mm: int | None = None
    source: str = "BIN"


def rows_for(identity, profiles):
    return mount_profile(identity, profiles)[1]


def mount_profile(identity, profiles):
    """Select one whole SD or BIN profile for the mounted identity."""
    if type(identity) is not str or not valid_identity(identity):
        return None, {}
    profiles = tuple(profiles)
    # The original flat fixture is scoped exclusively to the first 17 mm.
    if profiles and all(isinstance(row, Calibration) for row in profiles):
        profiles = (LensProfile(NOMINAL_ID, profiles),)
    matches = [p for p in profiles if isinstance(p, LensProfile)
               and type(p.lens_id) is str and p.lens_id == identity]
    if any(type(p.source) is not str or p.source not in ("BIN", "SD") for p in matches):
        return None, {}
    # File structure is checked separately. Only a nonempty snapshot wins,
    # and it supplies the entire table for this mount.
    for source in ("SD", "BIN"):
        candidates = [p for p in matches if p.source == source]
        if not candidates:
            continue
        if len(candidates) != 1:
            return None, {}
        profile, = candidates
        minimum = profile.minimum_mm
        if minimum is not None and (type(minimum) is not int or minimum <= 0):
            return None, {}
        rows = _usable_rows(profile)
        if rows is None:
            return None, {}
        if rows:
            return source, rows
    return None, {}


def _usable_rows(profile):
    """Validate SD in distance order before filtering, returning None on damage.

    BIN rows may arrive in any order. Ignore invalid rows and drop only
    distances with multiple valid rows. An empty selection returns {}.
    """
    strict = profile.source == "SD"
    if strict and type(profile.rows) is not tuple:
        return None
    minimum = profile.minimum_mm
    rows = {}
    previous = -1
    seen = set()
    for row in profile.rows:
        if (not isinstance(row, Calibration) or type(row.lens_id) is not str
                or row.lens_id != profile.lens_id or not valid_preset(row.preset_mm)):
            if strict:
                return None
            continue
        if not valid_pulse_window(row.nominal_pulse, row.observed_deviation):
            if strict:
                return None
            continue
        mm = row.preset_mm
        if strict:
            # Explicit SD rows follow the wire slots, including infinity.
            index = PRESETS_MM.index(mm)
            if index <= previous:
                return None
            previous = index
        else:
            # Remember discarded distances so a third row cannot restore one.
            if mm in seen:
                rows.pop(mm, None)
                continue
            seen.add(mm)
        if mm is None or minimum is None or mm >= minimum:
            rows[mm] = row
    return rows


def preset_mask(rows):
    return sum(1 << i for i, mm in enumerate(PRESETS_MM) if mm in rows)


def qualify(observations, lens_id, preset_mm, *, repeats_per_direction,
            max_pulse_deviation):
    """Return a measured preset only when both directions meet the supplied criteria."""
    if not valid_identity(lens_id):
        raise ValueError("Missing lens identity")
    if not valid_preset(preset_mm):
        raise ValueError("Unknown Snap Focus preset")
    if (type(repeats_per_direction) is not int or repeats_per_direction < 2
            or type(max_pulse_deviation) is not int or max_pulse_deviation < 0):
        raise ValueError("Invalid calibration criteria")
    groups = {"near": [], "far": []}
    for observation in observations:
        if observation.lens_id != lens_id or observation.preset_mm != preset_mm:
            continue
        if not valid_preset(observation.preset_mm):
            raise ValueError("Unknown observation preset")
        if type(observation.pulse) is not int or not 0 <= observation.pulse <= 0xFFFF:
            raise ValueError("Sample pulse must be an unsigned 16-bit integer")
        if observation.optically_verified is not True:
            raise ValueError("Sample did not meet optical acceptance")
        if observation.approach not in groups:
            raise ValueError("Unknown approach direction")
        groups[observation.approach].append(observation.pulse)
    if any(len(group) < repeats_per_direction for group in groups.values()):
        raise ValueError("Insufficient samples from both directions")
    pulses = groups["near"] + groups["far"]
    nominal = round(median(pulses))
    deviation = max(abs(pulse - nominal) for pulse in pulses)
    if deviation > max_pulse_deviation:
        raise ValueError("Observed pulse deviation exceeds the calibration criterion")
    return Calibration(lens_id, preset_mm, nominal, deviation)
