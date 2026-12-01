"""PopDyn figures for the checked packs, drawn with the v4 plot helpers."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import trout_popdyn_v4_analyze as v4
from zip_reports.figures import Made
from zip_reports.prompts import allow

_LINESTYLES = ("-", "--", "-.", ":")

_LANDSCAPE = (
    ("caribou_habitat", "Caribou habitat", "Habitat index", "fig07_caribou_habitat.png"),
    ("moose_habitat", "Moose habitat", "Habitat index", "fig08_moose_habitat.png"),
    ("crd", "Caribou range disturbance", "Proportion of range", "fig09_crd.png"),
    ("footprint", "Footprint", "Fraction", "fig10_footprint.png"),
    ("linear_km", "Linear footprint density", "km/km²", "fig11_linear.png"),
    ("cutblocks", "Cutblocks", "Fraction", "fig12_cutblocks.png"),
    ("rsf_harvdist", "Harvest disturbance", "Index", "fig13_harvdist.png"),
)


@contextmanager
def _bound(labels, colors, fig_dir: Path):
    saved = (v4.ORDER, v4.COLOR, v4.LS, v4.FIG)
    v4.ORDER = list(labels)
    v4.COLOR = dict(colors)
    v4.LS = {lab: _LINESTYLES[i % len(_LINESTYLES)] for i, lab in enumerate(labels)}
    v4.FIG = fig_dir
    fig_dir.mkdir(parents=True, exist_ok=True)
    try:
        yield
    finally:
        v4.ORDER, v4.COLOR, v4.LS, v4.FIG = saved


def draw(data: dict, colors: dict[str, str], fig_dir: Path, options: dict, log) -> list[Made]:
    v4.setup_style()
    labels = list(data["labels"])
    made: list[Made] = []
    with _bound(labels, colors, fig_dir):
        if any(allow(options, key, "population") for key in ("caribou_n", "moose_n", "wolf_n", "lambda", "n_vs_k")):
            made.extend(_population(data, labels, colors, log, options))
        if allow(options, "mortality", "mortality"):
            made.extend(_mortality(data, labels, log))
        if any(allow(options, key, "landscape") for key in (
            "caribou_habitat", "moose_habitat", "crd", "footprint", "linear", "cutblocks", "harvdist"
        )):
            made.extend(_landscape(data, labels, log, options))
        if any(allow(options, key, "bars") for key in ("bar_n", "bar_habitat", "bar_crd")):
            made.extend(_bars(data, labels, log, options))
        if allow(options, "harvest", "harvest"):
            item = _harvest(data, labels, colors, log)
            if item:
                made.append(item)
    return made


def _population(data, labels, colors, log, options) -> list[Made]:
    made = []
    tot = data["pop"]
    for species, key, fname in (
        ("Caribou", "caribou_n", "fig01_caribou_n.png"),
        ("Moose", "moose_n", "fig02_moose_n.png"),
        ("Wolf", "wolf_n", "fig03_wolf_n.png"),
    ):
        if not allow(options, key, "population"):
            continue
        rows = [r for r in tot if r["species"] == species]
        if not _has(rows, labels):
            log(f"Skipped {species} N: no total-population rows.")
            continue
        v4.plot_lines(rows, f"{species} population", "Total population (animals)", fname)
        made.append(Made(fname, f"{species} population. Total number of animals by calendar year."))
    if allow(options, "lambda", "population"):
        lam = [r for r in data["lambda"] if r["species"] == "Caribou"]
        if _has(lam, labels):
            v4.plot_lines(lam, "Caribou finite rate of increase", "Lambda", "fig04_caribou_lambda.png", hline=1.0)
            made.append(Made(
                "fig04_caribou_lambda.png",
                "Caribou finite rate of increase (lambda). The horizontal line at 1 is a stable population.",
            ))
        else:
            log("Skipped caribou lambda: no lambda rows.")
    if allow(options, "n_vs_k", "population"):
        if _n_vs_k(tot, data["k"], labels, colors):
            made.append(Made(
                "fig05_caribou_n_vs_k.png",
                "Caribou population (solid line) and carrying capacity (dotted line), in animals.",
            ))
        else:
            log("Skipped caribou N and K: no rows.")
    return made


def _has(rows, labels) -> bool:
    return any(r["label"] in labels for r in rows)


def _n_vs_k(tot, krows, labels, colors) -> bool:
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    drew = False
    for lab in labels:
        npts = [r for r in tot if r["label"] == lab and r["species"] == "Caribou"]
        kpts = [r for r in krows if r["label"] == lab and r["species"] == "Caribou"]
        if npts:
            drew = True
            ax.plot(
                [r["calendar"] for r in npts],
                [r["value"] for r in npts],
                color=colors[lab],
                ls=v4.LS[lab],
                lw=1.8,
                label=f"{lab} N",
            )
        if kpts:
            drew = True
            ax.plot(
                [r["calendar"] for r in kpts],
                [r["value"] for r in kpts],
                color=colors[lab],
                ls=":",
                lw=1.2,
                alpha=0.8,
            )
    if not drew:
        plt.close(fig)
        return False
    ax.set_title("Caribou N (solid) and carrying capacity K (dotted)")
    ax.set_xlabel("Calendar year")
    ax.set_ylabel("Animals")
    ax.legend(ncol=2, frameon=False, fontsize=8)
    fig.tight_layout()
    v4.savefig("fig05_caribou_n_vs_k.png")
    return True


def _mortality(data, labels, log) -> list[Made]:
    made = []
    for lab in labels:
        fname = f"mort_{_slug(lab)}.png"
        pts = [
            r
            for r in data["mort"]
            if r["label"] == lab and r["species"] == "Caribou" and str(r.get("item", "")).startswith("Total deaths from ")
        ]
        if not pts:
            log(f"Skipped mortality stack for {lab}: no caribou death rows.")
            continue
        v4.plot_mortality_stack(data["mort"], lab, fname)
        made.append(Made(fname, f"Caribou deaths by cause for {lab}."))
    return made


_SERIES_KEY = {"linear_km": "linear", "rsf_harvdist": "harvdist"}


def _landscape(data, labels, log, options) -> list[Made]:
    made = []
    ind = [r for r in data["ind"] if r["statistic"] == "Weighted Average"]
    for key, title, ylab, fname in _LANDSCAPE:
        if not allow(options, _SERIES_KEY.get(key, key), "landscape"):
            continue
        rows = [dict(r, calendar=r["year"]) for r in ind if r["series"] == key and r["label"] in labels]
        if key == "linear_km" and not rows:
            rows = [
                dict(r, calendar=r["year"])
                for r in ind
                if r["series"] == "rsf_linear_log1p" and r["label"] in labels
            ]
            title, ylab = "Linear features (log1p)", "Index"
        if not rows:
            log(f"Skipped {title}: that sheet is not in the selected zips.")
            continue
        v4.plot_lines(rows, title, ylab, fname)
        made.append(Made(fname, f"{title}. {ylab} by year."))
    return made


def _bars(data, labels, log, options) -> list[Made]:
    made = []
    ep = {r["label"]: r for r in data["endpoints"]}
    use_n20 = any(ep.get(lab, {}).get("caribou_n20") is not None for lab in labels)
    year = 20 if use_n20 else next((ep[lab]["caribou_last_year"] for lab in labels if ep.get(lab, {}).get("caribou_last_year")), "")
    n_key = "caribou_n20" if use_n20 else "caribou_n_last"
    if allow(options, "bar_n", "bars"):
        n_data = {lab: {"Caribou N": ep[lab].get(n_key)} for lab in labels}
        n_title = f"Caribou population at year {year}"
        if _bars_if(n_data, n_title, "Animals", "fig15_caribou_n_bars.png", log):
            made.append(Made("fig15_caribou_n_bars.png", f"{n_title}, in animals."))
    if allow(options, "bar_habitat", "bars"):
        hab_year = next((ep[lab]["hab_last_year"] for lab in labels if ep.get(lab, {}).get("hab_last_year")), "")
        hab = {
            lab: {"Caribou habitat": ep[lab].get("hab_caribou_last"), "Moose habitat": ep[lab].get("hab_moose_last")}
            for lab in labels
        }
        hab_title = f"Habitat at {hab_year}"
        if _bars_if(hab, hab_title, "Habitat index", "fig16_habitat_bars.png", log):
            made.append(Made("fig16_habitat_bars.png", f"{hab_title}. Caribou and moose habitat index."))
    if allow(options, "bar_crd", "bars"):
        crd = {lab: {"Total CRD": ep[lab].get("crd_last")} for lab in labels}
        crd_year = next((ep[lab].get("crd_last_year") for lab in labels if ep.get(lab, {}).get("crd_last_year")), "")
        crd_title = f"Caribou range disturbance at {crd_year}"
        if _bars_if(crd, crd_title, "Proportion of range", "fig17_crd_bars.png", log):
            made.append(Made("fig17_crd_bars.png", f"{crd_title}, as a proportion of the range."))
    return made


def _bars_if(data, title, ylab, fname, log) -> bool:
    clean = {}
    for lab, series in data.items():
        clean[lab] = {k: (np.nan if v is None else v) for k, v in series.items()}
    if not clean or all(all(np.isnan(v) for v in series.values()) for series in clean.values()):
        log(f"Skipped {fname}: no endpoint values.")
        return False
    v4.plot_grouped_bars(clean, title, ylab, fname)
    return True


def _harvest(data, labels, colors, log) -> Made | None:
    forest = data.get("forest") or {}
    timber = forest.get("timber") or []
    if not any(r["label"] in labels for r in timber):
        log("Skipped harvest stack: no forest_projection_report.xlsx in the selected zips.")
        return None
    units = forest.get("unit") or {}
    periods = sorted({r["start"] for r in timber if r["label"] in labels and r["metric"] == "Area - Affected"})
    if not periods:
        log("Skipped harvest stack: no timber Area-Affected rows.")
        return None
    fig, axes = plt.subplots(1, len(labels), figsize=(3.1 * max(len(labels), 1), 4.2), sharey=True)
    if len(labels) == 1:
        axes = [axes]
    unit_names = {units.get(lab) for lab in labels if units.get(lab)}
    pretty = next(iter(unit_names)).replace("_", " ").title() if len(unit_names) == 1 else "Harvest unit"
    for ax, lab in zip(axes, labels):
        unit = units.get(lab)
        green = {
            r["start"]: r["km2"]
            for r in timber
            if r["label"] == lab and r["metric"] == "Area - Affected" and r["unit"] == unit
        }
        salv = {
            r["start"]: r["km2"]
            for r in forest.get("salvage") or []
            if r["label"] == lab and r["metric"] == "Total Sum" and r["unit"] == unit
        }
        t = [green.get(p, 0) for p in periods]
        s = [salv.get(p, 0) for p in periods]
        x = np.arange(len(periods))
        ax.bar(x, t, color=colors[lab], label="Green-tree")
        ax.bar(x, s, bottom=t, color="#F4B183", label="Salvage")
        ax.set_xticks(x)
        ax.set_xticklabels([str(p) for p in periods], rotation=45, ha="right")
        ax.set_title(lab)
        ax.set_xlabel("Period start")
        ax.legend(frameon=False, fontsize=7)
    axes[0].set_ylabel(f"{pretty} km² / period")
    fig.suptitle("Harvest: green-tree plus salvage", color="#1F4E79")
    fig.tight_layout()
    v4.savefig("fig_harvest_stack.png")
    return Made(
        "fig_harvest_stack.png",
        "Harvest by period. Green-tree area with salvage stacked above it, in km².",
    )


def _slug(label: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in label).strip("_").lower() or "pack"
