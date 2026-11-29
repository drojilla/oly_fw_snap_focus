"""Verify stock dispatch landmarks on the exact PEN-F 3101 main image."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import struct

BASE = 0x60021020
MAIN_SHA256 = "a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4"
COMMAND_TABLE = 0x601BD3D0
EXPECTED = {1: 0x60172218, 2: 0x6017225D, 3: 0x60172268,
            4: 0x60172273, 11: 0x60172290, 0x1003: 0x6017230B}


def verify_preimages(main, windows):
    """Compare reviewed CPU address ranges against their exact stock hashes."""
    if not windows:
        raise ValueError("No preimage windows supplied")
    for window in windows:
        start = int(window["start"], 16) - BASE
        end = int(window["end"], 16) - BASE
        if not 0 <= start < end <= len(main):
            raise ValueError(f'Invalid preimage range: {window["name"]}')
        if sha256(main[start:end]).hexdigest() != window["sha256"]:
            raise ValueError(f'Unexpected preimage: {window["name"]}')


def check(main):
    if sha256(main).hexdigest() != MAIN_SHA256:
        raise ValueError("Requires the exact PEN-F 3101 main image")
    for command, expected in EXPECTED.items():
        key = command + 1
        for probe in range(64):
            offset = COMMAND_TABLE - BASE + 8 * ((key + probe) & 63)
            key_found, entry = struct.unpack_from("<II", main, offset)
            if key_found == key or key_found == 0:
                break
        if key_found != key or entry != expected:
            raise ValueError(f"Unexpected dispatch entry for {command:#x}")
        print(f"{command:#06x} -> {entry:#010x}")
    type_three = struct.unpack_from("<I", main, 0x601BD2A4 - BASE + 3 * 4)[0]
    if type_three != 0x60170D7A:
        raise ValueError("Unexpected dispatcher for request type 3")
    windows = json.loads(Path(__file__).with_name("focus-preimages.json").read_text())
    verify_preimages(main, windows)
    print(f"Verified exact-image table entries and {len(windows)} stock preimage hashes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("main", type=Path)
    check(parser.parse_args().main.read_bytes())
