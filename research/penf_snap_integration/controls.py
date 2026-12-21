"""Logical commands. Assignment and dial direction are simulation inputs."""

# The same switch event is used for both levels. Never infer a clear level from it.
MF_SWITCH = 0x02021519

# The 3101 translator picks the same row for loss and setup. Trouble also
# requires re-identification. Neither notification attests to a usable lens.
LENS_NOTICES = (0x04060000, 0x04060060)

# Direct key translations at 0x609b5164 and 0x609b51b4. The sleep
# indication is a separate application event (row 0x60dafc58).
PLAY_PRESS, MOVIE_PRESS = 0x02000087, 0x0200120A
MOVIE_RELEASE = MOVIE_PRESS + 0x10000
SLEEP_REQUEST = 0x03000055

# Values checked by stock_inputs against both the event and UI name tables.
# Keys map to (raw press, logical press). Each release adds 0x10000 and 1.
KEYS = {
    "1ST_RELEASE": (0x02000100, 0x2C),
    "2ND_RELEASE": (0x02000101, 0x30),
    "UP_KEY": (0x02000005, 0x34),
    "DOWN_KEY": (0x02000006, 0x38),
    "LEFT_KEY": (0x02000007, 0x3C),
    "RIGHT_KEY": (0x02000008, 0x40),
    "OK_KEY": (0x02000004, 0x44),
    "MENU_KEY": (0x02000089, 0x48),
    "CUSTOM_KEY": (0x0200000B, 0x5C),
    "CUSTOM2_KEY": (0x02001209, 0x60),
}
CHANGES = {
    "MODE_DIAL": (0x02021901, 0xAC),
    "MAIN_DIAL": (0x02031902, 0xAD),
    "SUB_DIAL": (0x02031903, 0xAE),
    "FOCUS_RING": (0x04060053, 0xAF),
    "ZOOM_RING": (0x04060051, 0xB0),
}
EVENTS = {
    raw + (release << 16): (logical + release, f"EV_{action}_{key}")
    for key, (raw, logical) in KEYS.items()
    for release, action in enumerate(("PRESS", "RELEASE"))
}
EVENTS.update({raw: (logical, f"EV_CHANGE_{key}") for key, (raw, logical) in CHANGES.items()})
