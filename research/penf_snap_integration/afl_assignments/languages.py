"""Cross-check PEN-F 3101 menu IDs, resource pairs and candidate glyph coverage."""

from dataclasses import replace
from functools import lru_cache
import re
from struct import pack, pack_into, unpack_from

from coexistence_stock import probe as stock
from check_focus_display import label
from penf_emulator import IMAGE, Region, execute, image_region
from snap_focus_locks import TAGS
from stock_inputs import require
from stock_mode import MODE_OBJECT

OSD_SHA = "e06330df45867f192e708254c996f93f622793583dd52a938ac7414e8cbc076e"
COMMON, FONT, TEXT = 0xA1FA6C00, 0xA2C63C00, 0xA2CE3C00
ORDERS = (0x60F5F790, 0x60F5F818)
LANGUAGE_WINDOWS = {
    "menu item": (0x60F7C464, 0x60F7C474), "factory": (0x60F3B7E8, 0x60F3B7F0),
    "selector": (0x60C98C34, 0x60C98E90), "orders": (ORDERS[0], 0x60F5F8E8),
    "LC names": (0x6098CE6F, 0x6098CE6F + 40*31),
    "notify": (0x60D1C8B2, 0x60D1C9DF), "current codes": (0x60FB34F4, 0x60FB3604),
    "resource load": (0x60D1CBCC, 0x60D1CDAD), "resource maps": (0x60FB37F4, 0x60FB3A2C),
}
SETTING, GETTER, SETTER, LOAD, LOG = 1509, 0x607359EF, 0x607363B3, 0x60735E1C, 0x60D1075C
STRINGS = 2892

# Original Snap text. Keep the two meanings separate from the stock lock routes.
NOTICES = {
    "enu": {"focus": "AFL blocked", "button": "Button blocked"},
    "esp": {"focus": "AFL bloqueado", "button": "Botón bloqueado"},
    "jpn": {"focus": "AFL無効", "button": "ボタン無効"},
}


def notice_language(mode, tag):
    """Select by setting 1509 after checking the active resource tag."""
    if type(mode) is not int or not 0 <= mode < len(TAGS) or TAGS[mode] != tag:
        return None
    return {0: "jpn", 4: "esp"}.get(mode, "enu")


def notice_asset(mode, tag, kind, *, fits=True):
    language = notice_language(mode, tag)
    if language is None or kind not in NOTICES[language]:
        return None
    return NOTICES[language][kind] if fits is True else "icon-" + kind


def check_glyphs(strings, index):
    """Return only the code points used by our text, never the stock font data."""
    required = set(map(ord, "".join(strings)))
    missing = required - index
    if missing:
        raise ValueError("Missing stock glyphs " + ", ".join(f"U+{cp:04X}" for cp in sorted(missing)))
    return sorted(required)


@lru_cache(maxsize=1)
def osd():
    data = (IMAGE.parent / "01_0101_41800020.decoded.bin").read_bytes()
    require(stock.digest(data) == OSD_SHA, "Requires exact decoded 3101 OSD")
    return data


def bank(index):
    # Same 16-byte directory as tools/penf_code_space_reference_audit.py, without Pillow.
    ptr, length, x, y = unpack_from("<4I", osd(), index * 16)
    offset = ptr - 0x41800020
    require(0 <= index < 70 and not (x or y) and
            126*16 <= offset < offset + length <= len(osd()), "OSD bank extent")
    return osd()[offset:offset + length]


def font_name(data, offset):
    full = data[offset:offset+64].decode("utf-16le").split("\0")[0]
    match = re.fullmatch("OlympusLanguage_([a-z]{3})tft", full)
    require(match, "Unknown language style")
    return match[1]


def glyph_index(font, font_id):
    """Infer a two-level index. No decoding of glyph outlines or raster data."""
    a, b = unpack_from("<II", font)
    require(FONT + 28 <= a and a + 24 == b and b + 16 <= FONT + len(font), "Font extent")
    ident, _, directory, primary = unpack_from("<4I", font, b - FONT)
    require(ident == font_id == unpack_from("<I", font, a - FONT)[0]
            and directory == a - 28, "Font identifier and directory")
    slots, glyphs = {}, set()
    for slot, high in enumerate(unpack_from("<7I", font, directory - FONT)):
        if not high:
            continue
        require(FONT <= high <= directory - 1024, "High byte table")
        found = set()
        for hi, page in enumerate(unpack_from("<256I", font, high - FONT)):
            if not page:
                continue
            require(FONT <= page <= directory - 2048, "Low byte table")
            for lo in range(256):
                width, height, ptr = unpack_from("<HHI", font, page - FONT + 8*lo)
                if ptr:
                    require(width and height and FONT <= ptr < directory, "Glyph descriptor")
                    found.add(256*hi + lo)
        slots[str(slot)] = len(found)
        glyphs.update(found)
    require(str(primary) in slots and "4" in slots, "Missing language or Latin slot")
    return primary, slots, glyphs


def resource(mode, strings, fonts, common_ids):
    text, font = bank(strings), bank(fonts)
    # Pointers at +0 and +4 bound the string index and locate the style table.
    first, style = unpack_from("<II", text)
    require(TEXT + 8 < first and first + 4*STRINGS == style and
            style + 138 <= TEXT + len(text), "String table extent")
    pointers = unpack_from(f"<{STRINGS}I", text, first - TEXT)
    require(pointers[0] == TEXT + 8 and
            all(a < b and b % 2 == 0 and text[b-TEXT-2:b-TEXT] == bytes(2)
                for a, b in zip(pointers, (*pointers[1:], first))), "String pointer bounds")
    name = font_name(text, style - TEXT + 74)
    ident = common_ids[name]
    primary, slots, glyphs = glyph_index(font, ident)
    used = set(map(ord, text[8:first-TEXT].decode("utf-16le"))) - {0, 10, 13}
    language = notice_language(mode, name)
    require(language is not None, "Unexpected setting 1509 and font tag pair")
    check_glyphs((*NOTICES[language].values(), *NOTICES["enu"].values()), glyphs)
    ranges = {"Latin extended": (0xC0, 0x250), "Greek": (0x370, 0x400),
              "Cyrillic": (0x400, 0x500), "Thai": (0xE00, 0xE80), "Kana": (0x3040, 0x3100),
              "Han": (0x4E00, 0xA000), "Hangul": (0xAC00, 0xD7B0)}
    scripts = {name: n for name, (lo, hi) in ranges.items()
               if (n := sum(lo <= cp < hi and chr(cp).isalpha() for cp in used))}
    return dict(tag=name, string_bank=strings, font_bank=fonts, font_id=ident, primary=primary,
                slots=slots, unique_glyphs=len(glyphs), indexed_units=len(used), scripts=scripts,
                unmatched_units=len(used - glyphs), infinity=0x221E in glyphs,
                string_sha256=stock.digest(text), font_sha256=stock.digest(font))


def inventory():
    require(stock.read(0x60F7C464, "3I") == (103, 17, SETTING)
            and stock.read(0x60F3B7E8, "2I") == (17, 0x60C98C34)
            and stock.read(0x60F5F8E4) == (0x60C98E0F,), "Language selector")
    orders = [stock.read(addr, "34I") for addr in ORDERS]
    require(all(sorted(order) == list(range(34)) for order in orders), "Menu orders")
    codes = dict(stock.read(0x60FB34F4 + 8*i, "2I") for i in range(34))
    strings = dict(stock.read(0x60FB37F4 + 8*i, "2I") for i in range(34))
    fonts = {mode: index for mode, option, index in
             (stock.read(0x60FB3914 + 8*i, "IHH") for i in range(34)) if option == 1}
    require(stock.read(0x60FB3904) == stock.read(0x60FB3A24) == (0xFFFF0000,)
            and set(codes) == set(strings) == set(fonts) == set(range(34))
            and len(set(codes.values())) == 34 and set(strings.values()) == set(range(1, 35))
            and set(fonts.values()) == set(range(35, 69)), "Language map")
    for lc in range(40):
        text = label(0x6098CE6F + lc*31)
        require(re.fullmatch(r"  LC_[A-Z_]+ +0x%02x" % lc, text), "LC diagnostic")
    # The common name order differs from both menu orders and from mode order.
    common = bank(0)
    start = unpack_from("<I", common, 12)[0] - COMMON
    require(0 <= start <= len(common) - 34*78, "Common font names")
    common_ids = {font_name(common, p+2): unpack_from("<H", common, p)[0]
                  for p in range(start, start + 34*78, 78)}
    rows = [dict(mode=mode, lc=codes[mode], menu_indexes=[order.index(mode) for order in orders],
                 **resource(mode, strings[mode], fonts[mode], common_ids)) for mode in range(34)]
    require(len({row["tag"] for row in rows}) == 34, "Repeated resource name")
    return dict(osd_sha256=OSD_SHA, common_sha256=stock.digest(bank(0)), strings_per_bank=STRINGS,
                excluded_lc=sorted(set(range(40)) - set(codes.values())), rows=rows)


def menu_choice(index, variant, mode):
    # Begin after the variant query. Supply the constructor's saved object and field pointer.
    base = stock.OBJ
    obj = bytearray(60)
    pack_into("<H", obj, 48, SETTING)
    stack = stock.ram("stack", stock.SP, bytes(4) + stock.word(base) + bytes(24))
    regs = dict(pc=0x60C98C7A, sp=stock.SP, d0=variant, a2=base + 48)
    mem = [stack, stock.ram("menu", base, bytes(obj)),
           image_region("choose", 0x60C98C7A, 0x60C98CA8)]
    choose = execute(mem, regs, 0x60C98CA8, limit=32, breakpoints=stock.WIRE)
    require(not choose["fault"] and choose["registers"]["pc"] == 0x60C98CA8, "Menu selection")
    obj = bytearray(stock.capture(choose, "menu"))
    count, = unpack_from("<H", obj, 50)
    order, = unpack_from("<I", obj, 56)
    require(count == 34 and order == ORDERS[int(variant in (2, 3, 5))] and 0 <= index < count,
            "Menu order and index")
    pack_into("<H", obj, 52, index)
    mem = [*stock.services(), Region("selected", base, bytes(obj)),
           image_region("order", order, order+136, "r"),
           image_region("accept", 0x60C98E0F, 0x60C98E53)]
    _, out, confirm = stock.path(0x60C98E0F, (SETTER,), mem, d0=0x900C)
    require((out["a0"], out["d0"], out["a1"], out["d1"], out["mdr"]) ==
            (MODE_OBJECT, SETTING, mode, 0, 0x60C98E53), "Language setting request")
    return dict(index=index, variant=variant, order=hex(order), mode=out["a1"],
                **stock.observed([choose, confirm]))


def load_language(mode, expected, *, fail=None):
    """Resume the language-change path with a modeled getter and resource loader."""
    regs = dict(pc=0x60D1CBCC, sp=stock.SP, a0=stock.OBJ, d0=1)
    memory = [*stock.services(), image_region("load", *LANGUAGE_WINDOWS["resource load"]),
              image_region("maps", *LANGUAGE_WINDOWS["resource maps"], "r"),
              stock.ram("stack", stock.SP - 128, bytes(192)),
              stock.ram("font", 0x61A8E32C, bytes(4)),
              stock.ram("strings", 0x6161886C, bytes(4)),
              stock.ram("style", 0x616188F8, bytes(4))]
    runs, requests = [], []

    def step(stop, ret=None, value=0):
        nonlocal regs, memory
        run = execute(memory, regs, stop, limit=1000, breakpoints=stock.WIRE)
        runs.append(run)
        out = run["registers"]
        require(not run["fault"] and out["pc"] == stop, (hex(stop), hex(out["pc"]), run["fault"]))
        if ret:
            site = run["before_last_instruction"]["pc"]
            require(out["mdr"] == ret and ret - site in (2, 7), "Language service call")
            size = stock.read(ret-1, "B")[0] if ret-site == 7 else 0
            require(out["sp"] + size == run["before_last_instruction"]["sp"], "Service frame")
            memory = stock.saved(memory, run)
            regs = dict(out, sp=out["sp"] + size, pc=ret, d0=value)
        return out

    get = step(GETTER, 0x60D1CBE6)
    require((get["a0"], get["d0"], get["a1"]) == (MODE_OBJECT, SETTING, stock.SP + 16),
            "Active language read")
    stack = next(r for r in memory if r.name == "stack")
    data = bytearray(stack.data)
    pack_into("<I", data, get["a1"] - stack.address, mode)
    memory[memory.index(stack)] = replace(stack, data=bytes(data))
    step(LOG, 0x60D1CBF9)
    for name, kind, before, ret, after, base in (
            ("font", 0, 0x60D1CC19, 0x60D1CC2B, 0x60D1CC3D, FONT),
            ("string", 2, 0x60D1CC78, 0x60D1CC8B, 0x60D1CC9E, TEXT)):
        step(LOG, before)
        load = step(LOAD, ret, 0 if fail == name else base)
        index = load["d0"]
        require((load["a0"], index, load["d1"]) == (MODE_OBJECT, expected[name + "_bank"], kind),
                "Unexpected load request")
        requests.append(index)
        step(LOG, after)
        if fail == name:
            step(LOG, 0x60D1CCB1)
            end = 0x60D1CCB2
            break
        if name == "string":
            memory.append(Region("string header", TEXT, bank(index)[:8]))
    else:
        step(LOG, 0x60D1CCD6)
        step(LOG, 0x60D1CCED)
        end = 0x60D1CD28
    out = step(end)
    run = runs[-1]
    require(out["d0"] == int(fail is None), "Loader return")
    require(stock.capture(run, "font") == stock.word(0 if fail == "font" else FONT)
            and stock.capture(run, "strings") + stock.capture(run, "style") ==
            (bytes(8) if fail else bank(requests[-1])[:8]), "Resource publication")
    return dict(mode=mode, requests=requests, fail=fail, status=out["d0"], boundary=hex(end),
                **stock.observed(runs))


def language_cases(langs):
    rows = langs["rows"]
    return dict(choices=[menu_choice(row["menu_indexes"][i], v, row["mode"])
                         for row in rows for i, v in enumerate((0, 2))],
                loads=[load_language(row["mode"], row) for row in rows],
                controls=[load_language(1, rows[1], fail=k) for k in ("font", "string")] +
                         [load_language(34, dict(font_bank=0), fail="font")])
