"""Shared PEN-F 3101 blocked-button text for the model, preview and space study."""

# Setting 1509 IDs, cross-checked against the saved language probe.
TAGS = ("jpn enu deu fra esp chs cht kor ptg ita rus csy nld sve dan nor fin "
        "hrv slv hun plk ell sky trk lvi eti lth ukr srb tha bgr ind msl rom").split()
NOTICES = {"enu": {"focus": "AFL blocked", "button": "Button blocked"}}


def notice_language(mode, tag):
    """Keep unknown pairs distinguishable for the stock resource checks."""
    if type(mode) is not int or not 0 <= mode < len(TAGS) or TAGS[mode] != tag:
        return None
    return "enu"


def notice_asset(mode, tag, kind, *, fits=True):
    """Fall back to English for a new press even if the menu pair is unknown."""
    language = notice_language(mode, tag) or "enu"
    if kind not in NOTICES[language]:
        return None
    return NOTICES[language][kind] if fits is True else "icon-" + kind
