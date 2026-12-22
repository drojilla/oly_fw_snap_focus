"""Carry the PEN-F 3101 AEL hold slot into a second key's stock handler."""

import argparse
import json
import sys

import probe
import sleep
from probe import DIRECT, HERE, classifier, lookup, press_frame, release, require, stock

REPORT = HERE / "two_keys.json"
# Reuse the reviewed assignment, service and getter windows without copying them.
MANIFESTS = {
    "evidence.json": "088bb47afc30343aaa9e70914644a71f949b313eb3adbbcfdf11b2149b60c070",
    "sleep.json": "905b849a26704601325c0ceacbeafa45037fdd63eeef59f8228f3f441d73afeb",
}


def report():
    stock.verify_engine()
    for name, digest in MANIFESTS.items():
        raw = (HERE / name).read_bytes()
        require(stock.digest(raw) == digest, name)
        stock.verify_preimages(stock.firmware(), json.loads(raw)["windows"])
    require(stock.read(0x609A4910) == (sleep.GET,), "Shooting getter slot")

    # The fixed key keeps action 7 even when setting 44 remaps Fn1 to 8.
    first, second = map(probe.key_info, (0xFC, 0x5C))
    hold, registry = press_frame(first, 0)
    require((hold["request"], hold["slot"]) == ("AEL1", 1), "First key hold")
    control = release(first, registry, lookup(first), classifier(0), DIRECT, False, 1)
    cases = []
    for mode44 in (0, 1):
        for flags in (0, sleep.AEL):
            # Service delivery is outside the handler. Vary only the getter
            # input in each pair. The hold's registry is identical in both.
            getter = sleep.query(flags)
            toggle, after = press_frame(second, 0, registry=registry, mode44=mode44,
                                        toggle=1 - mode44, latched=getter["value"])
            require(after == bytes(96), "Toggle left a held action")
            second_up = release(second, after, lookup(second, mode44=mode44), [], DIRECT, False, None)
            first_up = release(first, after, lookup(first), classifier(0), DIRECT, False, None)
            cases.append(dict(flags=flags, getter=getter, toggle=toggle,
                              toggle_release=second_up, hold_release=first_up))

    # A second hold replaces the owner of the same slot. The first up
    # returns early and leaves the entire array intact for the second up.
    other, replaced = press_frame(second, 0, registry=registry)
    early, _, run = stock.path(0x60BA51D7, (0x60BA51FE,),
                               probe.context(first, release=True, held=replaced),
                               lookup(first), limit=12000)
    require(stock.capture(run, "registry") == replaced, "Previous owner cleared the new hold")
    final = release(second, replaced, lookup(second), classifier(0), DIRECT, False, 1)
    return dict(firmware_sha256=stock.MAIN_SHA256, engine_sha256=stock.ENGINE_SHA256,
                manifests_sha256=MANIFESTS, keys=[first["callback"], second["callback"]],
                hold=hold, control_release=control, cases=cases,
                second_hold=dict(press=other, first_release=early, second_release=final))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    output = json.dumps(report(), indent=2, sort_keys=True) + "\n"
    if args.compare:
        require(output.encode() == REPORT.read_bytes(), "Two-key lock evidence changed")
        print("Two-key lock evidence matches byte for byte.")
    else:
        sys.stdout.write(output)
