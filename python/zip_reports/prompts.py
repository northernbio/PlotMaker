"""Turn a short plot request into the figures this window already draws.

The match is local. It does not call a model and it does not invent a chart type.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Plot:
    key: str
    kind: str
    group: str
    title: str


PLOTS: tuple[Plot, ...] = (
    Plot("habitat", "sequencer", "landscape", "Caribou habitat"),
    Plot("caribou_k", "sequencer", "landscape", "Caribou carrying capacity"),
    Plot("crd", "sequencer", "landscape", "Caribou range disturbance"),
    Plot("sc_caribou", "sequencer", "landscape", "Remaining caribou stand cost"),
    Plot("moose_habitat", "sequencer", "landscape", "Moose habitat"),
    Plot("linear", "sequencer", "landscape", "Linear features"),
    Plot("seasons", "sequencer", "seasons", "Seasonal habitat"),
    Plot("harvest", "sequencer", "harvest", "Harvest achieved"),
    Plot("chosen", "sequencer", "harvest", "Stands chosen"),
    Plot("gpkg_caribou", "sequencer", "gpkg", "Harvested caribou stand cost"),
    Plot("gpkg_moose", "sequencer", "gpkg", "Harvested moose stand cost"),
    Plot("gpkg_cumulative", "sequencer", "gpkg", "Cumulative harvest"),
    Plot("jaccard", "sequencer", "gpkg", "Stand overlap"),
    Plot("centroids", "sequencer", "gpkg", "Harvest centroids"),
    Plot("centroids_2025", "sequencer", "gpkg", "Year-1 harvest centroids"),
    Plot("tables", "sequencer", "tables", "Tables"),
    Plot("caribou_n", "popdyn", "population", "Caribou population"),
    Plot("moose_n", "popdyn", "population", "Moose population"),
    Plot("wolf_n", "popdyn", "population", "Wolf population"),
    Plot("lambda", "popdyn", "population", "Caribou lambda"),
    Plot("n_vs_k", "popdyn", "population", "Caribou N and K"),
    Plot("mortality", "popdyn", "mortality", "Caribou mortality"),
    Plot("caribou_habitat", "popdyn", "landscape", "Caribou habitat"),
    Plot("moose_habitat", "popdyn", "landscape", "Moose habitat"),
    Plot("crd", "popdyn", "landscape", "Caribou range disturbance"),
    Plot("footprint", "popdyn", "landscape", "Footprint"),
    Plot("linear", "popdyn", "landscape", "Linear footprint"),
    Plot("cutblocks", "popdyn", "landscape", "Cutblocks"),
    Plot("harvdist", "popdyn", "landscape", "Harvest disturbance"),
    Plot("bar_n", "popdyn", "bars", "Caribou population bars"),
    Plot("bar_habitat", "popdyn", "bars", "Habitat bars"),
    Plot("bar_crd", "popdyn", "bars", "CRD bars"),
    Plot("harvest", "popdyn", "harvest", "Harvest stack"),
    Plot("tables", "popdyn", "tables", "Tables"),
)

_GPKG = (
    "gpkg_caribou",
    "gpkg_moose",
    "gpkg_cumulative",
    "jaccard",
    "centroids",
    "centroids_2025",
)
_SEQ_LANDSCAPE = ("habitat", "caribou_k", "crd", "sc_caribou", "moose_habitat", "linear")
_POP_LANDSCAPE = (
    "caribou_habitat",
    "moose_habitat",
    "crd",
    "footprint",
    "linear",
    "cutblocks",
    "harvdist",
)
_BARS = ("bar_n", "bar_habitat", "bar_crd")

# Longer phrases are tried first. A matched span is not used again.
_PHRASES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("sequencer", "remaining stand cost", ("sc_caribou",)),
    ("sequencer", "caribou stand cost", ("sc_caribou",)),
    ("sequencer", "moose stand cost", ("gpkg_moose",)),
    ("sequencer", "mean caribou", ("gpkg_caribou",)),
    ("sequencer", "seasonal habitat", ("seasons",)),
    ("sequencer", "carrying capacity", ("caribou_k",)),
    ("sequencer", "range disturbance", ("crd",)),
    ("sequencer", "caribou habitat", ("habitat",)),
    ("sequencer", "combined habitat", ("habitat",)),
    ("sequencer", "moose habitat", ("moose_habitat",)),
    ("sequencer", "linear footprint", ("linear",)),
    ("sequencer", "linear features", ("linear",)),
    ("sequencer", "stands chosen", ("chosen",)),
    ("sequencer", "chosen stands", ("chosen",)),
    ("sequencer", "harvest achieved", ("harvest",)),
    ("sequencer", "cumulative harvest", ("gpkg_cumulative",)),
    ("sequencer", "year 1 centroid", ("centroids_2025",)),
    ("sequencer", "2025 centroid", ("centroids_2025",)),
    ("sequencer", "stand overlap", ("jaccard",)),
    ("sequencer", "stand cost", ("sc_caribou",)),
    ("sequencer", "geopackage", _GPKG),
    ("sequencer", "centroids", ("centroids", "centroids_2025")),
    ("sequencer", "centroid", ("centroids", "centroids_2025")),
    ("sequencer", "landscape", _SEQ_LANDSCAPE),
    ("sequencer", "cumulative", ("gpkg_cumulative",)),
    ("sequencer", "seasonal", ("seasons",)),
    ("sequencer", "seasons", ("seasons",)),
    ("sequencer", "denlinear", ("linear",)),
    ("sequencer", "jaccard", ("jaccard",)),
    ("sequencer", "harvest", ("harvest", "chosen")),
    ("sequencer", "habitat", ("habitat", "moose_habitat")),
    ("sequencer", "linear", ("linear",)),
    ("sequencer", "disturbance", ("crd",)),
    ("sequencer", "markdown", ("tables",)),
    ("sequencer", "tables", ("tables",)),
    ("sequencer", "gpkg", _GPKG),
    ("sequencer", "crd", ("crd",)),
    ("sequencer", "csv", ("tables",)),
    ("popdyn", "finite rate of increase", ("lambda",)),
    ("popdyn", "caribou population", ("caribou_n",)),
    ("popdyn", "moose population", ("moose_n",)),
    ("popdyn", "wolf population", ("wolf_n",)),
    ("popdyn", "range disturbance", ("crd",)),
    ("popdyn", "harvest disturbance", ("harvdist",)),
    ("popdyn", "linear footprint", ("linear",)),
    ("popdyn", "carrying capacity", ("n_vs_k",)),
    ("popdyn", "caribou habitat", ("caribou_habitat",)),
    ("popdyn", "moose habitat", ("moose_habitat",)),
    ("popdyn", "seasonal habitat", ()),
    ("popdyn", "mortality stack", ("mortality",)),
    ("popdyn", "endpoint bars", _BARS),
    ("popdyn", "population bars", ("bar_n",)),
    ("popdyn", "habitat bars", ("bar_habitat",)),
    ("popdyn", "harvest stack", ("harvest",)),
    ("popdyn", "growth rate", ("lambda",)),
    ("popdyn", "finite rate", ("lambda",)),
    ("popdyn", "n versus k", ("n_vs_k",)),
    ("popdyn", "versus k", ("n_vs_k",)),
    ("popdyn", "n vs k", ("n_vs_k",)),
    ("popdyn", "cut blocks", ("cutblocks",)),
    ("popdyn", "caribou n", ("caribou_n",)),
    ("popdyn", "moose n", ("moose_n",)),
    ("popdyn", "wolf n", ("wolf_n",)),
    ("popdyn", "bar chart", _BARS),
    ("popdyn", "crd bars", ("bar_crd",)),
    ("popdyn", "landscape", _POP_LANDSCAPE),
    ("popdyn", "population", ("caribou_n", "moose_n", "wolf_n")),
    ("popdyn", "mortality", ("mortality",)),
    ("popdyn", "cutblocks", ("cutblocks",)),
    ("popdyn", "footprint", ("footprint",)),
    ("popdyn", "endpoint", _BARS),
    ("popdyn", "habitat", ("caribou_habitat", "moose_habitat")),
    ("popdyn", "wolves", ("wolf_n",)),
    ("popdyn", "lambda", ("lambda",)),
    ("popdyn", "lamda", ("lambda",)),
    ("popdyn", "deaths", ("mortality",)),
    ("popdyn", "linear", ("linear",)),
    ("popdyn", "harvest", ("harvest",)),
    ("popdyn", "timber", ("harvest",)),
    ("popdyn", "salvage", ("harvest",)),
    ("popdyn", "disturbance", ("crd",)),
    ("popdyn", "markdown", ("tables",)),
    ("popdyn", "tables", ("tables",)),
    ("popdyn", "moose", ("moose_n",)),
    ("popdyn", "wolf", ("wolf_n",)),
    ("popdyn", "bars", _BARS),
    ("popdyn", "crd", ("crd",)),
    ("popdyn", "csv", ("tables",)),
)

_STOP = {
    "a", "an", "the", "and", "or", "of", "for", "to", "me", "my", "i", "please",
    "show", "draw", "make", "want", "with", "on", "off", "plot", "plots", "figure",
    "figures", "graph", "graphs", "chart", "charts", "line", "lines", "compare",
    "comparison", "only", "just", "exactly", "also", "add", "plus", "keep",
    "including", "include", "all", "everything", "every", "no", "not", "without",
    "except", "skip", "exclude", "excluding", "but", "from", "in", "at", "by",
    "vs", "versus", "zip", "zips", "scenario", "scenarios", "both", "these",
    "those", "this", "that", "some", "any", "using", "use", "selected", "check",
    "tick", "tab", "output", "outputs", "kind", "types", "type", "specific",
    "ask", "request", "md", "too", "as", "well", "into", "over", "under",
}


@dataclass(frozen=True)
class Interpretation:
    ok: bool
    message: str
    figures: dict[str, frozenset[str]]
    unrecognized: tuple[str, ...]


def allow(options: dict, key: str, group: str) -> bool:
    """True when this figure should be drawn.

    With no ``figures`` set, the group checkbox decides. A request sets
    ``figures`` to the keys it named.
    """
    figures = options.get("figures")
    if figures is None:
        return bool(options.get(group))
    return key in figures


def default_figures(kind: str) -> set[str]:
    """Figures checked when the window first opens. GeoPackage stays off."""
    return {plot.key for plot in PLOTS if plot.kind == kind and plot.group != "gpkg"}


def figures_from_groups(kind: str, groups: dict[str, bool]) -> set[str]:
    return {plot.key for plot in PLOTS if plot.kind == kind and groups.get(plot.group)}


def groups_for(kind: str, figures: set[str]) -> dict[str, bool]:
    groups = {plot.group: False for plot in PLOTS if plot.kind == kind}
    for plot in PLOTS:
        if plot.kind == kind and plot.key in figures:
            groups[plot.group] = True
    return groups


def titles_for(kind: str, figures: set[str]) -> list[str]:
    return [plot.title for plot in PLOTS if plot.kind == kind and plot.key in figures]


def interpret_plot_prompt(text: str, current: dict[str, set[str]]) -> Interpretation:
    """Map a request onto sequencer and PopDyn figure keys.

    A list such as "caribou habitat and CRD" replaces the current selection.
    "also lambda" adds to it. "no harvest" removes from it. "all except harvest"
    starts from the full set, GeoPackage excluded, and drops harvest.
    """
    normalized = _normalize(text or "")
    if not normalized:
        return Interpretation(False, "Write the plots you want.", {}, ())

    phrases = [(phrase, keys) for _kind, phrase, keys in _PHRASES]
    _keys, occupied = _mark(normalized, phrases)
    unrecognized = _leftover(normalized, occupied)

    additive = bool(re.search(r"\b(also|add|plus|keep)\b", normalized))
    only = bool(re.search(r"\b(only|just|exactly)\b", normalized))
    changed: dict[str, frozenset[str]] = {}
    for kind in ("sequencer", "popdyn"):
        positive, negative = _polarity(normalized, kind)
        if not positive and not negative:
            continue
        base = set(current.get(kind) or ())
        if positive and (only or not additive):
            chosen = set(positive) - negative
        elif positive:
            chosen = base | positive
            chosen -= negative
        else:
            chosen = base - negative
        changed[kind] = frozenset(chosen)

    if not changed:
        return Interpretation(
            False,
            "No plot names found. Examples: caribou habitat, CRD, lambda, mortality, harvest, tables.",
            {},
            tuple(unrecognized),
        )

    parts = []
    for kind in ("sequencer", "popdyn"):
        if kind not in changed:
            continue
        label = "Cutblock Sequencer" if kind == "sequencer" else "Scenario PopDyn"
        names = titles_for(kind, changed[kind])
        parts.append(f"{label}: {', '.join(names) if names else '(none)'}")
    message = "Plot request — " + "; ".join(parts)
    if unrecognized:
        message += ". Unrecognized: " + " ".join(unrecognized)
    return Interpretation(True, message, changed, tuple(unrecognized))


def _polarity(normalized: str, kind: str) -> tuple[set[str], set[str]]:
    positive: set[str] = set()
    negative: set[str] = set()
    chunks = re.split(r"\b(?:but|except|without)\b", normalized)
    kind_phrases = [(phrase, keys) for item_kind, phrase, keys in _PHRASES if item_kind == kind]
    all_keys = tuple(default_figures(kind))
    kind_phrases = [*kind_phrases, ("all", all_keys), ("everything", all_keys), ("all plots", all_keys), ("all figures", all_keys)]
    for index, chunk in enumerate(chunks):
        inherited = index > 0
        bits = re.split(r"\b(?:no|not|skip|exclude|excluding)\b", chunk)
        for bit_index, bit in enumerate(bits):
            keys, _occupied = _mark(bit.strip(), kind_phrases)
            if not keys:
                continue
            if inherited or bit_index > 0:
                negative |= keys
            else:
                positive |= keys
    return positive, negative


def _normalize(text: str) -> str:
    lowered = text.lower().replace("'", "")
    lowered = re.sub(r"\bdo not\b", " not ", lowered)
    lowered = re.sub(r"[^a-z0-9]+", " ", lowered)
    return re.sub(r"\s+", " ", lowered).strip()


def _mark(text: str, phrases: list[tuple[str, tuple[str, ...]]]) -> tuple[set[str], list[bool]]:
    padded = f" {text.strip()} "
    occupied = [False] * len(padded)
    found: set[str] = set()
    ordered = sorted(phrases, key=lambda item: len(item[0]), reverse=True)
    for phrase, phrase_keys in ordered:
        needle = f" {phrase} "
        start = 0
        while True:
            at = padded.find(needle, start)
            if at < 0:
                break
            inner_start = at + 1
            inner_end = inner_start + len(phrase)
            if any(occupied[inner_start:inner_end]):
                start = at + 1
                continue
            for index in range(inner_start, inner_end):
                occupied[index] = True
            found.update(phrase_keys)
            start = at + len(needle)
    return found, occupied


def _leftover(normalized: str, occupied: list[bool]) -> list[str]:
    padded = f" {normalized} "
    words = []
    for match in re.finditer(r"[a-z0-9]+", padded):
        if any(occupied[match.start() : match.end()]):
            continue
        word = match.group()
        if word not in _STOP:
            words.append(word)
    return words


