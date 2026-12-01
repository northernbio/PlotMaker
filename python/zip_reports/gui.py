"""Desktop window for graphs and tables from ALCES zip exports.

Launch from the project root:

    python python/zip_reports/gui.py
    run_zip_reports_gui.bat
"""

from __future__ import annotations

import argparse
import sys
import threading
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
import tkinter as tk

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))

from zip_reports.jobs import run_popdyn, run_sequencer  # noqa: E402
from zip_reports.listing import ZipEntry, entries_for_paths, list_zips  # noqa: E402
from zip_reports.prompts import (  # noqa: E402
    figures_from_groups,
    groups_for,
    interpret_plot_prompt,
    titles_for,
)

SEQUENCER_DIR = ROOT / "Sequencer Spreadsheets" / "Abitibi Forest"
POPDYN_DIR = ROOT / "Scenario Spreadsheets" / "Trout Forest"

SEQUENCER_OUTPUTS = (
    ("landscape", "Landscape lines (habitat, K, CRD, stand cost, linear)"),
    ("seasons", "Seasonal habitat at the last snapshot"),
    ("harvest", "Harvest achieved and stands chosen"),
    ("tables", "Tables (endpoints, harvest, timer hashes, markdown)"),
    ("gpkg", "Harvest Sequence GeoPackage (local file only)"),
)
POPDYN_OUTPUTS = (
    ("population", "Population, lambda, and N versus K"),
    ("mortality", "Caribou mortality stack, one figure per zip"),
    ("landscape", "Landscape lines (habitat, CRD, footprint, linear, cutblocks)"),
    ("bars", "Endpoint bars"),
    ("harvest", "Harvest stack when the forest report is in the zip"),
    ("tables", "Tables (long CSV, endpoints, markdown)"),
)


class ZipReportApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("ALCES zip reports")
        self.geometry("1000x920")
        self.minsize(860, 720)
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)
        self.sequencer = SourcePanel(
            notebook,
            kind="sequencer",
            directory=SEQUENCER_DIR,
            runner=run_sequencer,
        )
        self.popdyn = SourcePanel(
            notebook,
            kind="popdyn",
            directory=POPDYN_DIR,
            runner=run_popdyn,
        )
        notebook.add(self.sequencer, text="Cutblock Sequencer")
        notebook.add(self.popdyn, text="Scenario PopDyn")


class SourcePanel(ttk.Frame):
    def __init__(self, master, *, kind: str, directory: Path, runner) -> None:
        super().__init__(master)
        self.kind = kind
        self.runner = runner
        self.entries: list[ZipEntry] = []
        self.checks: list[tk.BooleanVar] = []
        self._pinned: list[Path] | None = None
        self._kept_checks: dict[Path, bool] = {}
        self._check_again: set[Path] = set()
        self._running = False

        self.dir_var = tk.StringVar(value=str(directory))
        self.out_var = tk.StringVar(value=str(ROOT / "outputs" / "zip_reports" / directory.name))
        self.recursive = tk.BooleanVar(value=False)
        self.archived = tk.BooleanVar(value=False)
        self.output_vars = {
            "sequencer": {},
            "popdyn": {},
        }
        self._applying_prompt = False
        self.figure_filters: dict[str, frozenset[str] | None] = {"sequencer": None, "popdyn": None}
        self.plot_prompt_text = ""
        self.report_var = tk.BooleanVar(value=False)
        for kind_name, rows, off in (
            ("sequencer", SEQUENCER_OUTPUTS, {"gpkg"}),
            ("popdyn", POPDYN_OUTPUTS, set()),
        ):
            for key, _text in rows:
                var = tk.BooleanVar(value=key not in off)
                var.trace_add("write", lambda *_args, item=kind_name: self._on_output_toggle(item))
                self.output_vars[kind_name][key] = var
        ttk.Style(self).configure("ZipTitle.TCheckbutton", font=("Segoe UI", 10, "bold"))

        top = ttk.Frame(self)
        top.pack(fill="x", padx=8, pady=(8, 4))
        ttk.Label(top, text="Directory").pack(side="left")
        directory = ttk.Entry(top, textvariable=self.dir_var)
        directory.pack(side="left", fill="x", expand=True, padx=6)
        directory.bind("<Return>", lambda _event: self._rescan())
        ttk.Button(top, text="Browse", command=self._browse_dir).pack(side="left")
        ttk.Button(top, text="Refresh", command=self._refresh).pack(side="left", padx=(6, 0))

        flags = ttk.Frame(self)
        flags.pack(fill="x", padx=8)
        ttk.Checkbutton(flags, text="Include subfolders", variable=self.recursive, command=self._rescan).pack(side="left")
        ttk.Checkbutton(
            flags, text="Show archived (paths containing old)", variable=self.archived, command=self._rescan
        ).pack(side="left", padx=12)

        picks = ttk.Frame(self)
        picks.pack(fill="x", padx=8, pady=4)
        ttk.Button(picks, text="Select all", command=self._select_all).pack(side="left")
        ttk.Button(picks, text="Select none", command=self._select_none).pack(side="left", padx=6)
        ttk.Button(picks, text="Clear list", command=self._clear_group).pack(side="left")
        self.count_var = tk.StringVar(value="")
        ttk.Label(picks, textvariable=self.count_var).pack(side="left", padx=8)

        self.list_frame = _ScrollList(self)
        self.list_frame.pack(fill="both", expand=True, padx=8, pady=4)

        out = ttk.LabelFrame(self, text="Output")
        out.pack(fill="x", padx=8, pady=4)
        request = ttk.Frame(out)
        request.pack(fill="x", padx=8, pady=(6, 2))
        ttk.Button(request, text="Plot request", command=self._plot_request).pack(side="left")
        self.prompt_var = tk.StringVar(value="")
        ttk.Label(request, textvariable=self.prompt_var, wraplength=700, justify="left").pack(side="left", padx=8)
        for title, kind_name, rows in (
            ("Cutblock Sequencer", "sequencer", SEQUENCER_OUTPUTS),
            ("Landscape and PopDyn Simulator", "popdyn", POPDYN_OUTPUTS),
        ):
            group = ttk.LabelFrame(out, text=title)
            group.pack(fill="x", padx=8, pady=2)
            for key, text in rows:
                ttk.Checkbutton(group, text=text, variable=self.output_vars[kind_name][key]).pack(anchor="w", padx=8, pady=1)
        ttk.Checkbutton(
            out,
            text="Word report (.docx) of the selected plots, with a caption for each figure",
            variable=self.report_var,
        ).pack(anchor="w", padx=8, pady=(4, 0))
        dest = ttk.Frame(out)
        dest.pack(fill="x", padx=8, pady=6)
        ttk.Label(dest, text="Folder").pack(side="left")
        ttk.Entry(dest, textvariable=self.out_var).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(dest, text="Browse", command=self._browse_out).pack(side="left")

        self.run_btn = ttk.Button(self, text="Run", command=self._start)
        self.run_btn.pack(anchor="w", padx=8, pady=(2, 4))
        self.log = ScrolledText(self, height=10, wrap="word", font=("Consolas", 9))
        self.log.pack(fill="both", expand=False, padx=8, pady=(0, 8))
        self.reload()

    def reload(self) -> None:
        if self._pinned is not None:
            self._show(
                entries_for_paths(self._pinned),
                empty_message="None of the chosen zip files could be read.",
                chosen_only=True,
            )
            return
        directory = Path(self.dir_var.get())
        if not directory.is_dir():
            self._show([], empty_message="That folder was not found.")
            return
        self._show(
            list_zips(directory, recursive=self.recursive.get(), include_archived=self.archived.get()),
            empty_message="No zip files in this folder.",
        )

    def _rescan(self) -> None:
        self._pinned = None
        self._kept_checks = {}
        self._check_again = set()
        self.reload()

    def _refresh(self) -> None:
        typed = Path(self.dir_var.get())
        if self._pinned is not None and typed == _common_directory(self._pinned):
            self._kept_checks = {_path_key(entry.path): var.get() for entry, var in zip(self.entries, self.checks)}
            self._check_again = set()
            self.reload()
            return
        self._rescan()

    def _clear_group(self) -> None:
        self._pinned = None
        self._kept_checks = {}
        self._check_again = set()
        self._show([], empty_message="No zips selected. Browse to choose a folder or zip files.")

    def _show(self, entries: list[ZipEntry], *, empty_message: str, chosen_only: bool = False) -> None:
        for child in self.list_frame.inner.winfo_children():
            child.destroy()
        self.checks.clear()
        self.entries = entries
        if not entries:
            ttk.Label(self.list_frame.inner, text=empty_message).pack(anchor="w")
            self.count_var.set("0 selected")
            return
        own_here = any(entry.kind == self.kind for entry in self.entries)
        if chosen_only:
            banner = "These are the zip files you picked."
            ttk.Label(self.list_frame.inner, text=banner, wraplength=820, justify="left").pack(anchor="w", pady=(0, 6))
        else:
            foreign = [entry for entry in self.entries if entry.enabled and entry.kind != self.kind]
            if foreign:
                kind_name = "Scenario PopDyn" if foreign[0].kind == "popdyn" else "Cutblock Sequencer"
                if own_here:
                    banner = f"{kind_name} zips in this list can be selected. Run writes their own figures."
                else:
                    banner = f"These are {kind_name} zips. Select the rows you want. Run writes the {kind_name} figures."
                ttk.Label(self.list_frame.inner, text=banner, wraplength=820, justify="left").pack(anchor="w", pady=(0, 6))
        for entry in self.entries:
            if chosen_only:
                key_path = _path_key(entry.path)
                if key_path in self._check_again:
                    checked = entry.enabled
                elif key_path in self._kept_checks:
                    checked = self._kept_checks[key_path]
                else:
                    checked = entry.enabled
            else:
                checked = entry.kind == self.kind or (entry.enabled and not own_here)
            var = tk.BooleanVar(value=checked)
            self.checks.append(var)
            row = ttk.Frame(self.list_frame.inner)
            row.pack(fill="x", anchor="w", pady=2)
            state = "normal" if entry.enabled else "disabled"
            title = entry.parsed.label if entry.parsed.recognized else "Unrecognized"
            if entry.kind not in {self.kind, "unknown"}:
                title = f"{title}  ({'PopDyn zip' if entry.kind == 'popdyn' else 'Sequencer zip'})"
            ttk.Checkbutton(
                row,
                text=title,
                variable=var,
                state=state,
                style="ZipTitle.TCheckbutton",
                command=self._update_count,
            ).pack(side="left", anchor="n", padx=(0, 8))
            text = ttk.Frame(row)
            text.pack(side="left", fill="x", expand=True)
            note = ttk.Label(text, text=entry.note, wraplength=760, justify="left")
            note.pack(anchor="w")
            filename = ttk.Label(text, text=entry.path.name, foreground="#666666")
            filename.pack(anchor="w")
            if entry.enabled:
                for widget in (text, note, filename):
                    widget.bind("<Button-1>", lambda _event, item=var: self._toggle_row(item))
                    widget.configure(cursor="hand2")
        if chosen_only:
            self._kept_checks = {_path_key(entry.path): var.get() for entry, var in zip(self.entries, self.checks)}
            self._check_again = set()
        self._update_count()

    def _toggle_row(self, var: tk.BooleanVar) -> str:
        var.set(not var.get())
        self._update_count()
        return "break"

    def _update_count(self) -> None:
        chosen = sum(1 for var, entry in zip(self.checks, self.entries) if var.get() and entry.enabled)
        self.count_var.set(f"{chosen} selected")

    def _select_all(self) -> None:
        for var, entry in zip(self.checks, self.entries):
            if entry.enabled:
                var.set(True)
        self._update_count()

    def _select_none(self) -> None:
        for var in self.checks:
            var.set(False)
        self._update_count()

    def _browse_dir(self) -> None:
        """Add zip files chosen in the Windows file dialog. Cancel leaves the list."""
        chosen = filedialog.askopenfilenames(
            parent=self.winfo_toplevel(),
            title="Add zip files",
            initialdir=str(self._browse_start()),
            filetypes=[("Zip files", "*.zip"), ("All files", "*.*")],
        )
        if not chosen:
            return
        paths = [Path(item) for item in self.tk.splitlist(chosen)]
        zips = [path for path in paths if path.suffix.lower() == ".zip"]
        if not zips:
            self._write("No zip files selected.")
            return
        self._last_browse = zips[0].parent
        self._use_zips(zips)

    def _browse_start(self) -> Path:
        last = getattr(self, "_last_browse", None)
        if last is not None and Path(last).is_dir():
            return Path(last)
        initial = Path(self.dir_var.get()) if self.dir_var.get() else ROOT
        if initial.is_dir():
            return initial
        if initial.parent.is_dir():
            return initial.parent
        return ROOT

    def _use_zips(self, paths: list[Path]) -> None:
        files = [_path_key(path) for path in paths]
        previous = {_path_key(entry.path): var.get() for entry, var in zip(self.entries, self.checks)}
        ordered: list[Path] = []
        seen: set[Path] = set()
        for path in [entry.path for entry in self.entries] + files:
            key = _path_key(path)
            if key in seen:
                continue
            seen.add(key)
            ordered.append(key)
        had_entries = bool(self.entries)
        self._kept_checks = previous
        self._check_again = set(files)
        self._pinned = ordered
        folder = _common_directory(ordered)
        self.dir_var.set(str(folder))
        if not had_entries:
            self.out_var.set(str(ROOT / "outputs" / "zip_reports" / folder.name))
        self.reload()

    def _browse_out(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.out_var.get() or str(ROOT))
        if chosen:
            self.out_var.set(chosen)

    def _groups(self) -> dict[str, list[Path]]:
        groups: dict[str, list[Path]] = {"sequencer": [], "popdyn": []}
        for var, entry in zip(self.checks, self.entries):
            if var.get() and entry.kind in groups:
                groups[entry.kind].append(entry.path)
        return groups

    def _options_for(self, kind: str) -> dict:
        chosen = self.figure_filters.get(kind)
        if chosen is not None:
            options = groups_for(kind, chosen)
            options["figures"] = set(chosen)
        else:
            options = {key: var.get() for key, var in self.output_vars[kind].items()}
        options["report"] = bool(self.report_var.get())
        return options

    def _current_figures(self, kind: str) -> set[str]:
        chosen = self.figure_filters.get(kind)
        if chosen is not None:
            return set(chosen)
        return figures_from_groups(kind, {key: var.get() for key, var in self.output_vars[kind].items()})

    def _on_output_toggle(self, kind: str) -> None:
        if self._applying_prompt:
            return
        if self.figure_filters.get(kind) is None:
            return
        self.figure_filters[kind] = None
        self._refresh_prompt_label()
        self._write("Plot request cleared. The output checkboxes are in use.")

    def _refresh_prompt_label(self) -> None:
        parts = []
        for kind in ("sequencer", "popdyn"):
            chosen = self.figure_filters.get(kind)
            if chosen is None:
                continue
            names = titles_for(kind, chosen)
            label = "Sequencer" if kind == "sequencer" else "PopDyn"
            if len(names) > 6:
                shown = ", ".join(names[:5]) + f", and {len(names) - 5} more"
            else:
                shown = ", ".join(names) if names else "(none)"
            parts.append(f"{label}: {shown}")
        self.prompt_var.set("  |  ".join(parts))

    def _plot_request(self) -> None:
        dlg = tk.Toplevel(self)
        dlg.title("Plot request")
        dlg.transient(self.winfo_toplevel())
        dlg.resizable(True, False)
        body = ttk.Frame(dlg, padding=10)
        body.pack(fill="both", expand=True)
        hint = (
            "Cutblock Sequencer: caribou habitat and CRD; seasonal habitat; harvest but no geopackage.\n"
            "Landscape and PopDyn: caribou population and lambda; mortality; endpoint bars.\n"
            "Say 'also' to add to the current ticks, or 'no harvest' to drop one set."
        )
        ttk.Label(body, text=hint, justify="left", wraplength=560).pack(anchor="w")
        prompt = tk.Text(body, width=64, height=5, wrap="word", font=("Segoe UI", 10))
        prompt.pack(fill="x", pady=(8, 0))
        if self.plot_prompt_text:
            prompt.insert("1.0", self.plot_prompt_text)
        prompt.focus_set()
        btns = ttk.Frame(body)
        btns.pack(fill="x", pady=(8, 0))

        def use(run: bool) -> None:
            text = prompt.get("1.0", "end").strip()
            result = self._apply_plot_request(text)
            if not result.ok:
                messagebox.showinfo("Plot request", result.message, parent=dlg)
                return
            dlg.destroy()
            if run:
                self._start()

        ttk.Button(btns, text="Use this request", command=lambda: use(False)).pack(side="left")
        ttk.Button(btns, text="Use and run", command=lambda: use(True)).pack(side="left", padx=6)
        ttk.Button(btns, text="Cancel", command=dlg.destroy).pack(side="left")
        dlg.bind("<Escape>", lambda _event: dlg.destroy())
        dlg.grab_set()
        self.wait_window(dlg)

    def _apply_plot_request(self, text: str):
        result = interpret_plot_prompt(
            text,
            {
                "sequencer": self._current_figures("sequencer"),
                "popdyn": self._current_figures("popdyn"),
            },
        )
        if not result.ok:
            return result
        self.plot_prompt_text = text.strip()
        self._applying_prompt = True
        try:
            for kind, figures in result.figures.items():
                self.figure_filters[kind] = figures
                groups = groups_for(kind, figures)
                for key, var in self.output_vars[kind].items():
                    var.set(bool(groups.get(key)))
        finally:
            self._applying_prompt = False
        self._refresh_prompt_label()
        self._write(result.message)
        return result

    def _plans(self) -> list[tuple]:
        plans = []
        several = sum(bool(paths) for paths in self._groups().values()) > 1
        for kind, paths in self._groups().items():
            if not paths:
                continue
            note = ""
            target_name = ""
            if several:
                target_name = "Sequencer" if kind == "sequencer" else "PopDyn"
            plans.append((kind, paths, self._options_for(kind), note, target_name))
        return plans

    def _start(self) -> None:
        if self._running:
            return
        plans = self._plans()
        if not plans:
            self._write("No zips selected.")
            return
        out = Path(self.out_var.get())
        self._running = True
        self.run_btn.configure(state="disabled")
        thread = threading.Thread(target=self._worker, args=(plans, out), daemon=True)
        thread.start()

    def _worker(self, plans, out) -> None:
        try:
            for kind, paths, options, note, target_name in plans:
                target = out / target_name if target_name else out
                if note:
                    self._write(note)
                self._write(f"Running {len(paths)} zip(s) → {target}")
                if kind == self.kind:
                    runner = self.runner
                elif kind == "sequencer":
                    runner = run_sequencer
                else:
                    runner = run_popdyn
                runner(paths, target, options, log=self._write)
            self._write("Done.")
        except Exception:
            self._write(traceback.format_exc())
        finally:
            self.after(0, self._finish)

    def _finish(self) -> None:
        self._running = False
        self.run_btn.configure(state="normal")

    def _write(self, message: str) -> None:
        def append() -> None:
            self.log.insert("end", message.rstrip() + "\n")
            self.log.see("end")

        self.after(0, append)


class _ScrollList(ttk.Frame):
    def __init__(self, master) -> None:
        super().__init__(master)
        self.canvas = tk.Canvas(self, highlightthickness=0, height=260)
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        self.inner.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.canvas.bind("<Configure>", self._fit)
        self.canvas.bind("<Enter>", lambda _e: self.canvas.bind_all("<MouseWheel>", self._wheel))
        self.canvas.bind("<Leave>", lambda _e: self.canvas.unbind_all("<MouseWheel>"))

    def _fit(self, event) -> None:
        self.canvas.itemconfigure(self.window, width=event.width)

    def _wheel(self, event) -> None:
        self.canvas.yview_scroll(int(-event.delta / 120), "units")


def _path_key(path: Path) -> Path:
    try:
        return Path(path).resolve()
    except OSError:
        return Path(path)


def _common_directory(paths: list[Path]) -> Path:
    parents = [Path(path).parent for path in paths]
    shared: list[str] = []
    for bits in zip(*(parent.parts for parent in parents)):
        if len(set(bits)) != 1:
            break
        shared.append(bits[0])
    if not shared:
        return parents[0]
    return Path(*shared)


def check_widgets() -> int:
    """Build the window and close it. Default data folders may be missing."""
    app = ZipReportApp()
    app.withdraw()
    app.update_idletasks()
    assert app.title() == "ALCES zip reports"
    for panel in (app.sequencer, app.popdyn):
        assert "landscape" in panel.output_vars["sequencer"]
        assert panel.output_vars["sequencer"]["landscape"].get() is True
        assert panel.output_vars["sequencer"]["gpkg"].get() is False
        assert "population" in panel.output_vars["popdyn"]
        assert panel.output_vars["popdyn"]["population"].get() is True
        assert panel.report_var.get() is False
    app.destroy()
    print("gui widgets ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Desktop window for ALCES zip reports")
    parser.add_argument("--check", action="store_true", help="Build the window, then destroy it")
    args = parser.parse_args(argv)
    if args.check:
        return check_widgets()
    ZipReportApp().mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
