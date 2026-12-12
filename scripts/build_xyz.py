#!/usr/bin/env python3
"""Part 1: raw spectra -> sorted x, y, z table (and optionally the colour map).

    python scripts/build_xyz.py config/build.yaml
    python scripts/build_xyz.py config/build.yaml --plot config/plot.yaml
    python scripts/build_xyz.py config/build.yaml --no-plot
    python scripts/build_xyz.py config/build.yaml --data "/data/12092026 run"   # another run

The raw-data paths (raw.folder, raw.x_file, raw.background, y.range_file) are relative to
data_dir, the run folder, so one line (or --data) switches every file to another run.
In output names "{run}" becomes the run name (the data_dir folder name, spaces -> "_") and
"{data}" the data_dir folder itself, e.g. output: "{data}/{run}_xyz.csv" saves next to the raw data.
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import yaml  # noqa: E402

from pdm.build import BuildOptions, build_xyz, write_table  # noqa: E402


def resolve(p, base: Path):
    if p is None:
        return None
    p = Path(p).expanduser()
    return str(p if p.is_absolute() else (base / p).resolve())


def data_dir(cfg: dict, base: Path) -> Path:
    """Run folder: cfg["data_dir"] (relative to the config) or the config's own folder."""
    d = cfg.get("data_dir")
    return Path(resolve(d, base)) if d else base


def run_name(cfg: dict, base: Path) -> str | None:
    """Name used for {run}: cfg["run_name"], else the data_dir folder name (spaces -> _)."""
    name = cfg.get("run_name") or (data_dir(cfg, base).name if cfg.get("data_dir") else None)
    return re.sub(r"\s+", "_", str(name).strip()) if name else None


def fill(p, **values):
    """Replace {run}, {data}, ... in a path; error if one is needed but unknown."""
    if p is None:
        return p
    s = str(p)
    for key, value in values.items():
        tag = "{" + key + "}"
        if tag in s:
            if not value:
                raise SystemExit(f"'{p}' uses {tag}, but data_dir is not set (give it in the "
                                 f"config or with --data)")
            s = s.replace(tag, str(value))
    return s


def options_from_config(cfg: dict, base: Path) -> BuildOptions:
    raw, y, x = cfg.get("raw") or {}, cfg.get("y") or {}, cfg.get("x") or {}
    data = data_dir(cfg, base)
    if cfg.get("data_dir") and not data.is_dir():
        raise SystemExit(f"data_dir not found: {data}")
    d = {
        "folder": resolve(raw.get("folder", "."), data),
        "format": raw.get("format", "z_only"),
        "x_file": resolve(raw.get("x_file"), data),
        "combine": raw.get("combine", "mean"),
        "cosmic_ray_sigma": raw.get("cosmic_ray_sigma"),
        "repeats": raw.get("repeats", "mean"),
        "background": resolve(raw.get("background"), data),
        "y_source": y.get("source", "filename"),
        "range_file": resolve(y.get("range_file"), data),
        "x_convert": x.get("convert"),
    }
    if raw.get("pattern"):
        d["pattern"] = raw["pattern"]
    if cfg.get("labels"):
        d["labels"] = cfg["labels"]
    return BuildOptions.from_dict(d)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("config", help="build.yaml")
    ap.add_argument("--data", help="run folder (data_dir), overrides the config; relative to here")
    ap.add_argument("--run", help="name for {run} in output names (default: the data folder name)")
    ap.add_argument("--output", help="table file (.csv/.xlsx), overrides the config")
    ap.add_argument("--plot", nargs="+", help="plot config(s); draw maps from the new table")
    ap.add_argument("--no-plot", action="store_true", help="only write the table")
    args = ap.parse_args(argv)

    cfg_path = Path(args.config).resolve()
    cfg = yaml.safe_load(cfg_path.read_text()) or {}
    base = cfg_path.parent
    if args.data:
        cfg["data_dir"] = str(Path(args.data).expanduser().resolve())
    if args.run:
        cfg["run_name"] = args.run
    run = run_name(cfg, base)
    print(f"config: {cfg_path}")
    opts = options_from_config(cfg, base)
    print(f"data:   {data_dir(cfg, base)}" + (f"  (run: {run})" if run else ""))

    t0 = time.time()
    data, rep = build_xyz(opts)
    data_folder = data_dir(cfg, base) if cfg.get("data_dir") else None
    out_cfg = fill(cfg.get("output", "xyz_table.csv"), run=run, data=data_folder)
    out = Path(args.output).resolve() if args.output else Path(resolve(out_cfg, base))
    write_table(data, out)
    print(rep.summary())
    print(f"x: {data.x.size} points, {data.x[0]:.6g} .. {data.x[-1]:.6g}; "
          f"y: {data.y.size} values, {data.y[0]:.6g} .. {data.y[-1]:.6g}; "
          f"z: {data.z.min():.6g} .. {data.z.max():.6g}")
    print(f"table: {out}  ({time.time() - t0:.1f} s)")

    if args.no_plot:
        plots = []
    elif args.plot:
        plots = [str(Path(p).resolve()) for p in args.plot]
    else:
        plots = cfg.get("plot") or []
        plots = [resolve(p, base) for p in ([plots] if isinstance(plots, str) else plots)]
    if plots:
        import plot_map
        for p in plots:
            plot_map.main([p, "--input", str(out)] + (["--run", run] if run else [])
                          + (["--data", str(data_folder)] if data_folder else []))


if __name__ == "__main__":
    main()
