"""Qualify measured presets without supplying guessed lens positions."""
from dataclasses import dataclass
from statistics import median

PRESETS_MM = (1000, 1500, 2000, 2500, 3500, 5000, None)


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
