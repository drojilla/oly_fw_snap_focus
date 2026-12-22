"""Planning assumptions for variant A. No firmware addresses are assigned."""

from calibration_loading.calibration_file import CHECK, HEADER, RECORD
from snap_focus_locks import CONTROLS, SOURCES

import catalogue

# Observation landmarks only. One hypothetical guarded trampoline per role.
# The stop witness and event scheduler have no known safe binding.
OBSERVATIONS = {
    1: {"presence": 0x6015C968, "manual level": 0x6015D3A0, "ring": 0x6015DD0B,
        "submission": 0x60172788, "retry": 0x60172B7B, "activation": 0x6018121B,
        "copy": 0x6017DE8A, "enqueue": 0x60180F4C, "callback": 0x60172799,
        "expiry": 0x60181530, "slot conflict": 0x601651C7},
    2: {"dial": 0x602BA07B, "Myset": 0x602BA0FB, "temporary mode": 0x602BA1BD},
    4: {"translation": 0x6075DD64, "release": 0x606B9403, "sleep": 0x606F6338,
        "wake": 0x606F63F4, "external AFL": 0x60737115, "take": 0x608154A0},
    5: {"application event": 0x60BB6521, "press": 0x60BA4EA3, "up": 0x60BA51D7,
        "alternate press": 0x60BA5298, "alternate up": 0x60BA5364,
        "MF change": 0x60B9FC11, "viewer": 0x60CB7E3B, "panel": 0x60CB83CD,
        "paint": 0x60BB95BD, "language": 0x60C98E6C},
}

# Low / high counts of checks, stores, calls and other bytes. Price far calls
# even in the low scenario when modeling separate interiors.
ADAPTERS = {
    "guards": ((12, 7, 4, 48), (20, 12, 8, 90)),
    "identity": ((6, 4, 1, 34), (10, 7, 2, 74)),
    "lens": ((23, 16, 9, 120), (38, 26, 16, 200)),
    "input": ((14, 10, 4, 70), (24, 16, 10, 112)),
    "locks": ((22, 16, 6, 100), (38, 28, 12, 180)),
    "display": ((12, 9, 7, 80), (22, 16, 12, 150)),
    "notice": ((8, 6, 3, 50), (14, 10, 5, 92)),
}
HYBRID = {
    "reader": ((12, 10, 6, 60), (24, 20, 12, 120)),
    "parser": ((22, 12, 4, 130), (36, 24, 8, 270)),
    "worker_and_policy": ((8, 6, 4, 60), (16, 12, 8, 120)),
}


def price(components, high):
    prices = {}
    for name, counts in components.items():
        check, store, call, extra = counts[high]
        prices[name] = (check * (15 if high else 11) + store * (9 if high else 5)
                        + call * 7 + extra)
    return prices


SELECTORS = {
    # Retrieving the ID, selecting a row, checking the generation and indexing.
    "en": ((0, 0, 0, 0), (0, 0, 0, 0)),
    "three": ((5, 2, 1, 20), (9, 4, 2, 44)),
    "all_comparison": ((4, 2, 1, 24), (8, 4, 2, 52)),
}


def estimates(option, high=False):
    stubs = {f"local_{section}": len(sites) * (64 if high else 40)
             for section, sites in OBSERVATIONS.items()}
    hooks = sum(map(len, OBSERVATIONS.values()))
    pool = catalogue.costs(option)
    sd_label = pool.pop("experimental")
    data = dict(calibration=HEADER.size + RECORD.size + CHECK.size,
                labels=catalogue.wide(catalogue.DISTANCES), lock_keys=len(SOURCES) * 4,
                notice_icons=2 * 32, **pool)
    adapters = price(dict(**ADAPTERS, selector=SELECTORS[option]), high)
    return dict(code={**stubs, **adapters}, ro=data,
                site_bytes=hooks * (10 if high else 5),
                sd_code=price(HYBRID, high), sd_ro=dict(path=16, experimental=sd_label, key=32))


# Coarse groups for arithmetic only, with each item rounded up to four bytes.
GROUPS = {
    1: "local_1 calibration lens",
    2: "local_2 input guards identity",
    3: "locks notice lock_keys selector notice_icons messages offsets",
    4: "local_4",
    5: "local_5 display heading other_states labels",
    6: "",
    8: "controller",
}
ADD_SD = {1: "reader", 5: "path key experimental", 6: "worker_and_policy", 8: "parser"}


def layout(capacity, controller, option, hybrid):
    costs = estimates(option)
    items = dict(controller=controller, **costs["code"], **costs["ro"])
    if hybrid:
        items.update(**costs["sd_code"], **costs["sd_ro"])
    rows = {}
    for section, group in GROUPS.items():
        names = group.split()
        if hybrid:
            names.extend(ADD_SD.get(section, "").split())
        size = sum((items.pop(name) + 3) & ~3 for name in names)
        rows[str(section)] = dict(items=names, bytes=size, slack=capacity[section] - size)
    if items:
        raise ValueError(f"Unbudgeted items {items}")
    total = sum(row["bytes"] for row in rows.values())
    return dict(sections=rows, bytes=total, slack=sum(capacity.values()) - total,
                arithmetic_fit=all(row["slack"] >= 0 for row in rows.values()), qualified=False)


def planning(rows, controller, option):
    capacity = {s["section"]: s["budget"]["interior"] for s in rows if s["budget"]}
    low, high = estimates(option), estimates(option, True)
    for scenario in (low, high):
        a = controller + sum(scenario["code"].values()) + sum(scenario["ro"].values())
        b = a + sum(scenario["sd_code"].values()) + sum(scenario["sd_ro"].values())
        scenario.update(first_raw=a, hybrid_raw=b, first_margin=sum(capacity.values()) - a,
                        hybrid_margin=sum(capacity.values()) - b)
    return dict(low=low, high=high, first=layout(capacity, controller, option, False),
                hybrid=layout(capacity, controller, option, True))


def ram(state, event):
    """One serialized event and one outstanding transaction, excluding stack."""
    return dict(first=dict(controller=state, event=event, lock_edges=len(CONTROLS) * 4 * 4,
                           generations_and_mode=8 * 4, lens_transaction=12 * 4,
                           display_and_notice=10 * 4, label_buffer=32 * 2),
                sd_extra=dict(sector=512, selected=RECORD.size, generations=4 * 4),
                qualified_bytes=0)
