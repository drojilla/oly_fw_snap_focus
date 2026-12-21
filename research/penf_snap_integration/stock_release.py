"""Continue the MF mismatch through the release service to the first shooting call.

Only diagnostic calls are modeled on this continuation. No shooting or
setting operation is executed. All writable state belongs to this fixture.
"""

from functools import lru_cache
from itertools import product
from struct import unpack_from

from stock_mode import WORKER, capture, checked, evidence, label, mode_case, require, saved, word
from penf_emulator import BASE, Region, call_function, execute, firmware, image_region

SHOOTING = 0x180021A0
CTRL, AFL, MOVIE = 0x607383C7, 0x60737115, 0x60BA6B24
SLOT, FLAG, SOURCE = 0x619A8C88, 0x6160A8F8, 0x601F8BB8
MARKER = 0xA5A5A5A5
CODE = (
    (0x60B9E2FC, 0x60B9E39A), (0x60BB90F0, 0x60BB910C), (0x607369EA, 0x60736A4A),
    (0x60BA88CA, 0x60BA88CF), (0x60BA62BD, 0x60BA62D2), (0x60B9BADE, 0x60B9BC10),
    (0x60B96298, 0x60B962C8),
)
DATA = (
    (0x609A4904, 0x609A4908), (0x609A499C, 0x609A49A0),
    (0x60DA0874, 0x60DA0C70), (0x60DA5FC0, 0x60DA6038),
    (0x60DA5670, 0x60DA5678), (0x60DA5928, 0x60DA592C),
)
# Diagnostic calls only. Each return must use the observed caller and frame size.
LOG = {
    0x60BB821A: {0x60B9E315: 16},
    0x60BB8205: {ret: 12 for ret in (0x60BB90FC, 0x60B9BB00, 0x60B9BB13,
                                      0x60B9BB26, 0x60B962B2, 0x60B962BD, 0x60B9BB45)},
    0x60BB85F6: {0x60BB9102: 4},
}
STOPS = (CTRL, AFL, MOVIE)
OBSERVE = (0x60B9FC82, 0x60B9BADE)


@lru_cache(maxsize=1)
def shooting():
    obj = checked([
        image_region("call", 0x60736A26, 0x60736A2B),
        image_region("constructor", 0x60736A4A, 0x60736A58),
        Region("frame", WORKER - 16, bytes(32), "rw"),
        Region("object", SHOOTING, b"\xA5" * 8, "rw", True),
    ], dict(pc=0x60736A26, sp=WORKER, a0=SHOOTING), 0x60736A2B)
    data = capture(obj, "object")
    require(data == word(0x609A48B8) + word(0), "Shooting constructor")
    names = Region("name pointers", 0x61600C34, image_region(
        "name pointer source", 0x601EEEF4, 0x601F04B4).data)
    runs = [obj]
    for pc, offset, expected, name in ((CTRL, 23, 0x20106, "Shooting::ctrlRelease"),
                                        (AFL, 17, 0x2012B, "Shooting::setAflState")):
        ident = unpack_from("<I", firmware(), pc + offset - BASE)[0]
        require(ident == expected, "Shooting service ID")
        result = call_function(0x606BC2C2, 0x606BC2F7, 0x80, 4, [names],
                               dict(d0=ident), limit=50)
        require(result["status"] == "returned" and label(result["registers"]["a0"]) == name,
                name)
        runs.append(result)
    # Identify the next method from its diagnostic argument only.
    movie = checked([image_region("movie name", MOVIE, MOVIE + 6)],
                    dict(pc=MOVIE, sp=WORKER), MOVIE + 6)
    require(label(movie["registers"]["a0"]) == "ctrlMovieEffect", "Movie effect name")
    runs.append(movie)
    require(image_region("initializer", SOURCE, SOURCE + 4).data == word(0), "release flag")
    regions = [image_region(f"release {a:x}", a, b) for a, b in CODE]
    regions += [image_region(f"table {a:x}", a, b, "r") for a, b in DATA]
    regions += [Region("shooting instance", SHOOTING, data),
                Region("shooting pointer", 0x6160286C, word(SHOOTING))]
    return regions, evidence(*runs)["inputs_sha256"]


def release_case(level, release, flag, *, variant=0):
    """Retain the same stack, registers and setting reads up to the shooting call."""
    extra, setup = shooting()
    regions, regs, runs = mode_case(level, 1 - level, 0, variant=variant, before_release=True)
    regions += [*extra, Region("release state", SLOT, word(release) + word(MARKER), "rw", True),
                Region("release option", FLAG, word(flag))]
    messages, observed = [], []
    for _ in range(15):
        result = execute(regions, regs, MOVIE, limit=4000,
                         breakpoints=(*LOG, CTRL, AFL, *(p for p in OBSERVE if p not in observed)))
        runs.append(result)
        regions = saved(regions, result)
        out = result["registers"]
        pc, ret = out["pc"], out["mdr"]
        require(not result["fault"] and pc in (*LOG, *STOPS, *OBSERVE),
                (hex(pc), result["fault"], result["status"]))
        if pc in STOPS:
            break
        if pc in OBSERVE:
            require(out["d0"] == (1 if pc == OBSERVE[0] else 0x5D), hex(pc))
            observed.append(pc)
            regs = out
            continue
        size = LOG[pc].get(ret)
        require(size is not None and firmware()[ret - BASE - 1] == size, "Diagnostic frame")
        if pc != 0x60BB85F6:
            messages.append(label(out["a1"]))
        regs = dict(out, sp=out["sp"] + size, pc=ret, d0=0)
    else:
        raise AssertionError("Unexpected release service loop")
    expected = CTRL if release == 1 else AFL if flag == 1 else MOVIE
    require(pc == expected and messages[0].startswith("endCtrlReleaseSubAppModuleRelease"), messages)
    require(observed == (list(OBSERVE) if pc == MOVIE else []), observed)
    require(capture(result, "release state") == word(release) + word(MARKER if release == 1 else 0),
            "Unexpected change to release words")
    arguments = {CTRL: (1, 0), AFL: (0, 1), MOVIE: (0x18, 0x5D)}
    require((out["d0"], out["d1"]) == arguments[pc], "Shooting call arguments")
    if pc == MOVIE:
        require(ret == 0x60B9BC10 and messages[5] == "FOCUS_CHANGE", messages)
    else:
        require(out["a0"] == SHOOTING and messages[-1] == ("ctrlRelease" if pc == CTRL else "setAflState"),
                "Shooting receiver")
        require(ret == (0x60B9E340 if pc == CTRL else 0x60BA62D2), "Shooting return PC")
    return dict(level=level, release=release, option=flag, variant=variant, setup=setup,
                boundary=hex(pc), d0=out["d0"], d1=out["d1"], **evidence(*runs))


def release_matrix():
    return [release_case(level, release, flag, variant=variant)
            for level, release, flag, variant in product((0, 1), (0, 1, 2), (0, 1, 2), (0, 1))]
