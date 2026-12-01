"""Read a Cutblock Sequencer or Scenario PopDyn zip name into a short label and a sentence.

Token meanings match the pack lists in ``trout_popdyn_r6_analyze``,
``trout_popdyn_r7_analyze``, and the sequencer role strings (rank 0 takes
the cheapest eligible stand, rank 1 the dearest, HS means the Scenario
run imported a Cutblock Sequencer harvest sequence).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# Irregular short labels already used in the r6 pack list.
KNOWN_LABELS = {
    "TLF-HS-R1-C-70-r6": "HS-R1",
    "TLF-HS-R0-Unrestricted-r6": "HS-Unr70",
    "TLF-HS-R0-U-50Pct-r6": "HS-Area50",
    "TLF-HS-R0-U-decreaseMoose-r6": "HS-U-dMoose",
    "TLF-HS-R0-U-decreaseWolves-r6": "HS-U-dWolf",
}

_TOKEN = {
    "nodchs": "nodchs",
    "nohs": "nohs",
    "decreasemoose": "dmoose",
    "decreasewolves": "dwolf",
    "75pctsalvage": "salvage75",
    "75salvage": "salvage75",
    "unrestricted": "unrestricted",
    "50pct": "area50",
    "area50": "area50",
    "moosearea50": "moosearea50",
    "moosecull": "moosecull",
    "moose2x": "moose2x",
    "cull10": "cull10",
    "baseline": "baseline",
    "base": "baseline",
    "r0u": "r0u",
    "hs": "hs",
    "wd": "wd",
    "rd": "rd",
    "arf": "arf",
    "tlf": "tlf",
    "trout": "trout",
    "churchill": "churchill",
    "kesagami": "kesagami",
    "ch": "ch",
    "r0": "r0",
    "r1": "r1",
    "c": "c",
    "s": "s",
    "m": "m",
    "u": "u",
    "70": "mill70",
}

_FOREST = {
    "arf": "Abitibi River Forest",
    "tlf": "Trout Lake Forest",
    "trout": "Trout Lake Forest",
    "churchill": "Churchill",
    "kesagami": "Kesagami",
}

_WEIGHT = {
    "C": "caribou-only stand cost",
    "S": "split weights",
    "M": "moose-only stand cost",
}


@dataclass(frozen=True)
class ParsedName:
    filename: str
    stem: str
    kind: str
    label: str
    sentence: str
    recognized: bool
    forest: str | None = None
    hs: bool | None = None
    rank: str | None = None
    weight: str | None = None
    mill70: bool = False
    unrestricted: bool = False
    nodchs: bool = False
    area50: bool = False
    salvage: str | None = None
    decrease_moose: bool = False
    decrease_wolves: bool = False
    moose2x: bool = False
    cull10: bool = False
    moosecull: bool = False
    moose_area50: bool = False
    baseline: bool = False
    pathway: str | None = None
    revision: str | None = None
    horizon: int | None = None
    churchill_range: bool = False


def describe(filename: str) -> ParsedName:
    """Parse a zip filename. ``filename`` may be a path."""
    base = Path(filename).name
    kind = "unknown"
    rest = base
    if re.match(r"(?i)^cutblock sequencer\s*-\s*", rest):
        kind = "sequencer"
        rest = re.sub(r"(?i)^cutblock sequencer\s*-\s*", "", rest)
    elif re.match(r"(?i)^scenarios\s*-\s*", rest):
        kind = "popdyn"
        rest = re.sub(r"(?i)^scenarios\s*-\s*", "", rest)
    rest = re.sub(r"(?i)\.zip$", "", rest).strip()
    stem = re.sub(r"\s+", "-", rest)
    flags = _flags(stem)
    if kind == "unknown":
        if flags["hs"] or flags["nohs"] or flags["wd"] or flags["rd"]:
            kind = "popdyn"
        elif flags["r0"] or flags["r1"] or flags["r0u"] or flags["nodchs"]:
            kind = "sequencer"
    parsed = _build(base, stem, kind, flags)
    return parsed


def color_for(parsed: ParsedName) -> str:
    """Series colour used by the existing Trout and ARF figures."""
    if parsed.decrease_wolves:
        return "#7030A0"
    if parsed.salvage or parsed.decrease_moose or parsed.rank == "1":
        return "#C45911"
    if parsed.nodchs:
        return "#6B6B6B"
    if parsed.area50 or parsed.moose_area50:
        return "#7CB342"
    if parsed.weight == "C":
        return "#1F4E79"
    if parsed.weight == "S":
        return "#1B7A6E"
    if parsed.weight == "M":
        return "#7B4B2A"
    if parsed.unrestricted or parsed.rank == "0U":
        return "#2E7D32"
    if parsed.hs is False:
        return "#5B9BD5"
    return "#1F4E79"


def _flags(stem: str) -> dict:
    out = {name: False for name in set(_TOKEN.values())}
    out["revision"] = None
    out["horizon"] = None
    out["unknown"] = []
    for raw in stem.split("-"):
        if not raw:
            continue
        key = _TOKEN.get(raw.lower())
        if key:
            out[key] = True
            continue
        if re.fullmatch(r"(?i)[rv]\d+", raw):
            out["revision"] = raw.lower() if raw[0].lower() == "r" else raw.lower()
            if raw[0] in "RV":
                out["revision"] = raw[0].lower() + raw[1:]
            continue
        if re.fullmatch(r"20\d\d", raw):
            out["horizon"] = int(raw)
            continue
        out["unknown"].append(raw)
    return out


def _build(filename: str, stem: str, kind: str, flags: dict) -> ParsedName:
    forest_code = next((code for code in ("arf", "tlf", "trout", "churchill", "kesagami") if flags[code]), None)
    weight = next((w for w in ("C", "S", "M") if flags[w.lower()]), None)
    if flags["r0u"]:
        rank = "0U"
    elif flags["r1"]:
        rank = "1"
    elif flags["r0"]:
        rank = "0"
    else:
        rank = None
    hs: bool | None
    if flags["nohs"]:
        hs = False
    elif flags["hs"]:
        hs = True
    else:
        hs = None
    salvage = "75" if flags["salvage75"] else None
    unrestricted = bool(flags["unrestricted"] or flags["u"] or rank == "0U")
    pathway = "WD" if flags["wd"] else "RD" if flags["rd"] else None
    recognized = any(
        (
            hs is not None,
            rank is not None,
            weight,
            flags["nodchs"],
            flags["area50"],
            salvage,
            flags["dmoose"],
            flags["dwolf"],
            pathway,
            flags["moose2x"],
            flags["cull10"],
        )
    )
    label = _label(
        stem,
        hs=hs,
        rank=rank,
        weight=weight,
        mill70=bool(flags["mill70"]),
        unrestricted=unrestricted,
        nodchs=bool(flags["nodchs"]),
        area50=bool(flags["area50"]),
        salvage=salvage,
        decrease_moose=bool(flags["dmoose"]),
        decrease_wolves=bool(flags["dwolf"]),
        moose2x=bool(flags["moose2x"]),
        cull10=bool(flags["cull10"]),
        moosecull=bool(flags["moosecull"]),
        moose_area50=bool(flags["moosearea50"]),
        baseline=bool(flags["baseline"]),
        pathway=pathway,
        churchill_range=bool(flags["ch"]),
        recognized=recognized,
    )
    sentence = _sentence(
        kind=kind,
        recognized=recognized,
        forest=_FOREST.get(forest_code) if forest_code else None,
        hs=hs,
        rank=rank,
        weight=weight,
        mill70=bool(flags["mill70"]),
        unrestricted=unrestricted and rank != "0U",
        rank_unrestricted=rank == "0U",
        nodchs=bool(flags["nodchs"]),
        area50=bool(flags["area50"] or flags["moosearea50"]),
        salvage=salvage,
        decrease_moose=bool(flags["dmoose"]),
        decrease_wolves=bool(flags["dwolf"]),
        moose2x=bool(flags["moose2x"]),
        cull10=bool(flags["cull10"]),
        moosecull=bool(flags["moosecull"]),
        baseline=bool(flags["baseline"]),
        pathway=pathway,
        revision=flags["revision"],
        horizon=flags["horizon"],
        churchill_range=bool(flags["ch"]),
    )
    return ParsedName(
        filename=filename,
        stem=stem,
        kind=kind,
        label=label,
        sentence=sentence,
        recognized=recognized,
        forest=_FOREST.get(forest_code) if forest_code else None,
        hs=hs,
        rank=rank,
        weight=weight,
        mill70=bool(flags["mill70"]),
        unrestricted=unrestricted,
        nodchs=bool(flags["nodchs"]),
        area50=bool(flags["area50"]),
        salvage=salvage,
        decrease_moose=bool(flags["dmoose"]),
        decrease_wolves=bool(flags["dwolf"]),
        moose2x=bool(flags["moose2x"]),
        cull10=bool(flags["cull10"]),
        moosecull=bool(flags["moosecull"]),
        moose_area50=bool(flags["moosearea50"]),
        baseline=bool(flags["baseline"]),
        pathway=pathway,
        revision=flags["revision"],
        horizon=flags["horizon"],
        churchill_range=bool(flags["ch"]),
    )


def _label(stem: str, **p) -> str:
    if not p["recognized"]:
        return stem or "Unrecognized"
    known = KNOWN_LABELS.get(stem)
    if known:
        return known
    parts: list[str] = []
    if p["churchill_range"]:
        parts.append("CH")
    if p["pathway"] and p["hs"] is None:
        parts.append(p["pathway"])
    if p["hs"] is True:
        parts.append("HS")
    elif p["hs"] is False:
        parts.append("NoHS")
    if p["hs"] is False and p["area50"]:
        parts.append("50pct")
        return "-".join(parts)
    if p["hs"] is False and p["salvage"]:
        parts.append("Salvage")
        return "-".join(parts)
    if p["nodchs"] and p["weight"] is None:
        if p["rank"] == "0" and p["hs"] is not None:
            parts.append("NoDCHS")
            return _tail(parts, p)
        if p["rank"] and p["hs"] is None:
            parts.append("R0" if p["rank"] == "0" else "R1" if p["rank"] == "1" else "R0U")
            parts.append("NoDCHS")
            return "-".join(parts)
    hide_rank = (
        p["hs"] is not None
        and p["rank"] == "0"
        and p["weight"] in {"C", "S", "M"}
    ) or (p["hs"] is not None and p["nodchs"] and p["weight"] is None)
    if p["rank"] and not hide_rank:
        parts.append({"0": "R0", "1": "R1", "0U": "R0U"}[p["rank"]])
    if p["nodchs"] and "NoDCHS" not in parts:
        parts.append("NoDCHS")
        if p["hs"] is None and p["weight"]:
            return "-".join(parts)
    if p["unrestricted"] and p["weight"] is None and p["mill70"] and p["hs"] is None and p["rank"] != "0U":
        parts.append("Unrestricted")
        return "-".join(parts)
    if p["unrestricted"] and p["weight"] is None and p["rank"] != "0U":
        parts.append("U" if p["hs"] is not None else "Unrestricted")
    elif p["weight"] and not (p["nodchs"] and p["hs"] is None):
        parts.append(p["weight"])
    if p["mill70"] and "Unrestricted" not in parts and not (p["nodchs"] and p["hs"] is None):
        parts.append("70")
    return _tail(parts, p)


def _tail(parts: list[str], p: dict) -> str:
    if p["area50"] or p["moose_area50"]:
        parts.append("Area50")
    if p["decrease_moose"]:
        parts.append("dMoose")
    if p["decrease_wolves"]:
        parts.append("dWolf")
    if p["moose2x"]:
        parts.append("Moose2x")
    if p["cull10"]:
        parts.append("Cull10")
    if p["moosecull"]:
        parts.append("MooseCull")
    if p["baseline"] and p["hs"] is False and not any(
        x in parts for x in ("50pct", "Salvage", "NoDCHS", "dMoose", "dWolf")
    ):
        parts.append("Base")
    elif p["baseline"] and p["hs"] is None:
        parts.append("Base")
    return "-".join(parts) if parts else "Unrecognized"


def _sentence(**p) -> str:
    if not p["recognized"]:
        return "Not a sequencer or PopDyn run name."
    bits: list[str] = []
    if p["hs"] is True:
        bits.append("Harvest sequence used")
    elif p["hs"] is False:
        bits.append("No imported sequence")
    headline = bool(p["area50"] or p["salvage"])
    if p["area50"]:
        bits.append("50% of baseline planned harvest")
    if p["salvage"]:
        bits.append("75% wildfire salvage" if p["salvage"] == "75" else "wildfire salvage")
    if p["baseline"] and p["hs"] is False and not headline:
        bits.append("baseline planned harvest")
    if p["rank"] and not headline:
        if p["rank"] == "0":
            bits.append("rank 0")
        elif p["rank"] == "1":
            bits.append("rank 1, dearest eligible stand first")
        elif p["rank_unrestricted"]:
            bits.append("rank 0, unrestricted composition")
    if p["nodchs"]:
        bits.append("Dynamic Caribou Habitat Schedule off")
    if p["weight"] and not headline and not (p["nodchs"] and p["kind"] == "sequencer" and p["weight"]):
        bits.append(_WEIGHT[p["weight"]])
    elif p["weight"] and not headline:
        bits.append(_WEIGHT[p["weight"]])
    if p["mill70"] and not (p["nodchs"] and p["kind"] == "sequencer"):
        bits.append("mill-conifer minimum 70%")
    if p["unrestricted"]:
        bits.append("unrestricted timber composition")
    if p["decrease_moose"] or p["moose2x"]:
        bits.append("increased moose hunting")
    if p["decrease_wolves"]:
        bits.append("increased wolf trapping and cull")
    if p["cull10"]:
        bits.append("wolf cull 10%")
    if p["moosecull"]:
        bits.append("increased moose hunting and wolf cull")
    if p["pathway"]:
        bits.append("wolf-density pathway" if p["pathway"] == "WD" else "range-disturbance pathway")
    if p["churchill_range"]:
        bits.append("Churchill range")
    if bits:
        bits[0] = bits[0][0].upper() + bits[0][1:]
    body = ", ".join(bits)
    if p["kind"] == "sequencer":
        tail = []
        if p["forest"]:
            tail.append(p["forest"])
        if p["horizon"]:
            tail.append(f"horizon {p['horizon']}")
        if p["revision"]:
            tail.append(f"revision {p['revision']}")
        if tail:
            body = f"{body}. {', '.join(tail)}"
    else:
        extra = []
        if p["revision"]:
            extra.append(f"revision {p['revision']}")
        if extra:
            body = ", ".join([body, *extra]) if body else ", ".join(extra)
    if body and not body.endswith("."):
        body += "."
    return body or "Not a sequencer or PopDyn run name."
