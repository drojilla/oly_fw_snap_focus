"""Reproducible, compact integration evidence without executable or image bytes."""

from hashlib import sha256
import json

from lab_paths import FOCUS, HERE, ROOT, add_inputs

add_inputs()
from check_focus_landmarks import verify_preimages
from penf_emulator import BASE, ENGINE, MAIN_SHA256, firmware

ENGINE_SHA256 = "12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267"


def digest(data):
    return sha256(data).hexdigest()


def summary(rows):
    canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {"cases": len(rows), "sha256": digest(canonical.encode())}


def verify_engine():
    if digest(ENGINE.read_bytes()) != ENGINE_SHA256:
        raise ValueError("This reproduction requires the GNU engine in penf-build-verified.json")


def verify_stock():
    if not __debug__:
        raise RuntimeError("Run without Python optimization so all probe assertions remain enabled")
    from stock_inputs import RELOCATIONS, WINDOWS

    verify_engine()
    image = firmware()
    windows = json.loads((HERE / "input-windows.json").read_text())
    actual = [(w["name"], int(w["start"], 16), int(w["end"], 16)) for w in windows]
    if actual != [row[:3] for row in WINDOWS + RELOCATIONS]:
        raise ValueError("Unexpected input regions")
    verify_preimages(image, windows)
    existing = json.loads((FOCUS / "focus-preimages.json").read_text())
    verify_preimages(image, existing)
    return {"main_sha256": MAIN_SHA256, "cpu_base": hex(BASE), "engine_sha256": ENGINE_SHA256,
            "input_windows": summary(windows), "focus_windows": summary(existing)}


HSL = ROOT / "patches/hsl/pen-f"
STOCK = "77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c"


def hsl_sources():
    report = json.loads((FOCUS / "hsl-reproduction.json").read_text())
    actual = {}
    for filename, expected in report["source_sha256"].items():
        source = (HSL / filename).resolve()
        if not source.is_relative_to(HSL):
            raise ValueError("HSL source outside the release directory")
        actual[filename] = digest(source.read_bytes())
        if actual[filename] != expected:
            raise ValueError(f"HSL source mismatch in {filename}")
    if len(actual) != 24 or report["stock_sha256"] != STOCK:
        raise ValueError("Unexpected HSL release")
    return actual


def stock_checks():
    from stock_inputs import check_tables, key_matrix, switch_matrix
    from stock_lens import lens_matrix

    result = verify_stock()
    for name, run in (("translation", check_tables), ("key_snapshots", key_matrix),
                      ("switch_delivery", switch_matrix)):
        result[name] = summary(run())
    result.update({k: summary(v) for k, v in lens_matrix().items()})
    return result
