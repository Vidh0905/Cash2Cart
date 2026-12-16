"""Indian festival and season calendar used by the forecaster.

Point festivals come from the `holidays` package (public + optional Indian holidays).
Navratri is derived from Dussehra (9 nights before it). Wedding and school-reopening seasons are
approximate fixed date windows: they are not holidays, so no library has them.
Each shop can switch festivals on or off; the lift is always learned from that shop's own history.
"""

import holidays
import pandas as pd

# key -> (label, days before, days after) of the demand window around the date
FESTIVALS = {
    "diwali": ("Diwali", 3, 3),
    "holi": ("Holi", 3, 3),
    "dussehra": ("Dussehra", 3, 3),
    "eid_fitr": ("Eid-ul-Fitr", 3, 3),
    "eid_adha": ("Eid-ul-Adha", 3, 3),
    "christmas": ("Christmas", 3, 3),
    "raksha_bandhan": ("Raksha Bandhan", 3, 3),
    "navratri": ("Navratri", 0, 8),
    "ganesh_chaturthi": ("Ganesh Chaturthi", 3, 3),
    "durga_puja": ("Durga Puja", 3, 3),
    "onam": ("Onam", 3, 3),
    "pongal": ("Pongal / Makar Sankranti", 3, 3),
    "chhath": ("Chhath Puja", 3, 3),
}

# Approximate seasons as (start month, start day, end month, end day). Edit to suit your region.
SEASONS = {
    "wedding_season": ("Wedding season", [(11, 15, 12, 15), (1, 25, 2, 25), (4, 20, 5, 20)]),
    "school_reopening": ("School reopening", [(4, 1, 4, 15), (6, 20, 7, 10)]),
}

ALL_KEYS = tuple(FESTIVALS) + tuple(SEASONS)


def catalog() -> list[dict]:
    """All selectable festivals/seasons, for the settings screen."""
    out = [{"key": k, "label": v[0], "kind": "festival"} for k, v in FESTIVALS.items()]
    out += [{"key": k, "label": v[0], "kind": "season"} for k, v in SEASONS.items()]
    return out


def normalize(selected) -> tuple[str, ...]:
    """None -> everything on. Otherwise keep only known keys, sorted (stable cache key)."""
    if selected is None:
        return tuple(sorted(ALL_KEYS))
    return tuple(sorted({k for k in selected if k in ALL_KEYS}))


def _key_for(parts: list[str]) -> list[str]:
    keys = []
    for p in parts:
        low = p.lower()
        if low == "diwali (deepavali)" or low.startswith("diwali"):
            keys.append("diwali")
        elif low == "holi":
            keys.append("holi")
        elif low == "dussehra":
            keys.append("dussehra")
        elif low.startswith("dussehra (mahashtami"):
            keys.append("durga_puja")
        elif low.startswith("id-ul-fitr"):
            keys.append("eid_fitr")
        elif low.startswith("id-ul-zuha"):
            keys.append("eid_adha")
        elif low == "christmas":
            keys.append("christmas")
        elif low.startswith("raksha bandhan"):
            keys.append("raksha_bandhan")
        elif low.startswith("ganesh chaturthi"):
            keys.append("ganesh_chaturthi")
        elif low == "onam":
            keys.append("onam")
        elif low == "pongal":
            keys.append("pongal")
        elif "chhath" in low:
            keys.append("chhath")
    return keys


def point_days(start, end, enabled=None) -> list[tuple[pd.Timestamp, str]]:
    """[(date, key)] for enabled point festivals between start and end inclusive."""
    on = set(normalize(enabled))
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    cal = holidays.country_holidays(
        "IN",
        years=range(start.year - 1, end.year + 2),
        categories=("public", "optional"),
        language="en_IN",
    )
    out = []
    for d, name in cal.items():
        ts = pd.Timestamp(d)
        for key in _key_for([p.strip() for p in name.split(";")]):
            dates = [ts]
            if key == "dussehra" and "navratri" in on:
                out.append((ts - pd.Timedelta(days=9), "navratri"))
            if key in on:
                for t in dates:
                    out.append((t, key))
    return sorted({(d, k) for d, k in out if start <= d <= end and k in on})


def windows(start, end, enabled=None) -> list[tuple[str, pd.Timestamp, pd.Timestamp]]:
    """[(key, first day, last day)] of enabled festival windows that overlap start..end."""
    on = set(normalize(enabled))
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    out = []
    for d, key in point_days(start - pd.Timedelta(days=10), end + pd.Timedelta(days=10), on):
        _, pre, post = FESTIVALS[key]
        ws, we = d - pd.Timedelta(days=pre), d + pd.Timedelta(days=post)
        if we >= start and ws <= end:
            out.append((key, ws, we))
    for key, (_, spans) in SEASONS.items():
        if key not in on:
            continue
        for y in range(start.year - 1, end.year + 2):
            for sm, sd, em, ed in spans:
                ws = pd.Timestamp(year=y, month=sm, day=sd)
                we = pd.Timestamp(year=y + (1 if em < sm else 0), month=em, day=ed)
                if we >= start and ws <= end:
                    out.append((key, ws, we))
    return sorted(out, key=lambda x: (x[1], x[0]))
