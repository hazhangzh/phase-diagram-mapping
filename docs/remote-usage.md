# Running on a Linux server over SSH (from a Mac)

Step by step: connect, set up the Python environment, add your configs, build the x, y, z
table from raw spectra and draw the colour maps, then copy the figures back to the Mac.

Placeholders used below:

| Placeholder | Meaning |
|---|---|
| `<user>@<server>` | your SSH login |
| `~/phase-diagram-mapping` | where this repository is on the server |
| `/data/<run>` | one measurement run on the server (contains `xvector.txt` and `map/`) |
| `my_run` | a short name for the run, used in config and output file names |

## 1. Connect

On the Mac, in Terminal:

```bash
ssh <user>@<server>
```

For long jobs work inside `tmux`, so a dropped connection does not stop them:
`tmux new -s pl` to start, `tmux attach -t pl` to come back after reconnecting.

## 2. Go to the program folder

First time on this server:

```bash
git clone https://github.com/hazhangzh/phase-diagram-mapping.git ~/phase-diagram-mapping
```

Every time:

```bash
cd ~/phase-diagram-mapping
git pull
```

## 3. Activate the virtual environment (or create it with uv)

If `.venv` already exists:

```bash
source .venv/bin/activate
python -c "import numpy, matplotlib, yaml; print('ok')"
```

If `.venv` is missing or that check fails, create it with [uv](https://docs.astral.sh/uv/).
Install uv first if `uv --version` is not found:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.local/bin/env
```

Then:

```bash
uv venv .venv
uv pip install -r requirements.txt
source .venv/bin/activate
```

The prompt now starts with `(.venv)` and `python` is the environment's Python. Run
`source .venv/bin/activate` again after every login.

## 4. Put the raw data on the server

Skip if the data is already there. On the Mac (second Terminal window):

```bash
rsync -av --exclude '*:Zone.Identifier' "/path/on/mac/<run>" <user>@<server>:/data/
```

Check the layout on the server:

```bash
ls "/data/<run>"
ls "/data/<run>/map" | head
wc -l "/data/<run>/xvector.txt"
```

Expected:

```
<run>/
├── xvector.txt              x points (wavelength, nm), one per line
└── map/
    ├── 1_1_-5.00004V.txt    <step index>_<run index>_<voltage>V.txt
    ├── 2_1_-4.98004V.txt    one line per x point, one column per CCD row
    └── 1_background.txt     other names are skipped and listed
```

## 5. Build config: raw files → x, y, z table

Copy the template. Files ending in `.local.yaml` are git-ignored, so they stay on the server.

```bash
cp config/build.yaml config/my_run.build.local.yaml
nano config/my_run.build.local.yaml
```

Lines to change (quote paths with spaces):

```yaml
data_dir: "/data/<run>"    # the run folder: the only path that changes between runs
raw:
  folder: map              # relative to data_dir
  x_file: xvector.txt      # relative to data_dir
  combine: mean            # average the CCD rows of each line
  background: null         # a laser-off dark spectrum, once you have one
x:
  convert: nm_to_eV        # null keeps nm
labels:
  x: Energy (eV)
  y: Bottom Gate (V)
  z: PL (counts)
output: "{data}/{run}_xyz.csv"   # {data} = data_dir, {run} = its folder name; quotes needed
plot: my_run.plot.local.yaml     # draw the map right after; a list for several; null = table only
```

`{run}` is the data folder name with spaces turned into `_` (`/data/12092026 wse2 gated` →
`12092026_wse2_gated`); set `run_name:` to choose another. The table and maps are saved in the
run folder next to `map/`, so each run keeps its own results. For one results folder instead,
use e.g. `output: ../output/{run}_xyz.csv` (relative to the config file).

In nano: `Ctrl+O`, `Enter` to save, `Ctrl+X` to exit.

## 6. Plot config

```bash
cp config/plot.yaml config/my_run.plot.local.yaml
nano config/my_run.plot.local.yaml
```

```yaml
input: "{data}/{run}_xyz.csv"    # {data} and {run} are passed on by build_xyz.py
output: "{data}/{run}_map"
scales: [linear, log]      # both maps; the log one is saved as *_log.*
labels:
  y: {name: Bottom Gate, unit: V}
map:
  y_range: null            # e.g. [-4, 2] to zoom; the colour range then fits that window
  z_range: null            # e.g. [1100, 2000] to fix the colour range
  rasterize_map: false     # true = much smaller PDF/SVG, text still editable
```

For an extra map (e.g. a zoom), copy this file again, say to `my_run.plot_zoom.local.yaml`,
change `y_range`, `scales` and `output` (e.g. `"{data}/{run}_map_zoom"`), and list both under
`plot:` in the build config.

## 7. Run

Table and maps in one go:

```bash
python scripts/build_xyz.py config/my_run.build.local.yaml
```

Another run with the same settings, without editing anything:

```bash
python scripts/build_xyz.py config/my_run.build.local.yaml --data "/data/<other run>"
cd "/data/<other run>" && python ~/phase-diagram-mapping/scripts/build_xyz.py ~/phase-diagram-mapping/config/my_run.build.local.yaml --data .
```

Example output:

```
config: .../config/my_run.build.local.yaml
data:   /data/<run>  (run: <run>)
500 raw files, 500 steps, 1 run(s) per step, 13 column(s) per file
skipped (name does not match the pattern): 1_background.txt, target.txt
x: 2048 points, 1.604 .. 1.77987; y: 500 values, -5.00004 .. 4.99994; ...
table: /data/<run>/<run>_xyz.csv
/data/<run>/<run>_map.png  (.tiff .pdf .svg)
/data/<run>/<run>_map_log.png  (...)
```

Redraw maps from the existing table (no rebuild):

```bash
python scripts/plot_map.py config/my_run.plot.local.yaml --data "/data/<run>"
python scripts/plot_map.py config/my_run.plot_zoom.local.yaml --data "/data/<run>"
python scripts/plot_map.py config/my_run.plot.local.yaml --data "/data/<run>" --scales log --formats png --dpi 300
```

Only the table: `python scripts/build_xyz.py config/my_run.build.local.yaml --no-plot`.

## 8. Copy the figures to the Mac

On the Mac:

```bash
rsync -av "<user>@<server>:/data/<run>/*.png" ~/Desktop/pl_maps/
open ~/Desktop/pl_maps
```

Alternatively, VS Code with the Remote-SSH extension edits the YAML files and previews the PNGs
on the server directly.

## 9. Troubleshooting

| Message / symptom | What to do |
|---|---|
| `Font 'Arial' not found … falling back to DejaVu Sans` | Copy Arial from the Mac into `fonts/` (command below). |
| `N lines but the x file has M points` | `xvector.txt` does not belong to this run. |
| `steps [...] have the same y` | Forward and backward sweep in one folder: split them into two folders. |
| `no files … match the pattern` | File names differ (e.g. another unit than `V`): edit `raw.pattern`. |
| Large PDF/SVG files | Set `rasterize_map: true`. |

Copy Arial from the Mac (run on the Mac):

```bash
scp "/System/Library/Fonts/Supplemental/Arial.ttf" "/System/Library/Fonts/Supplemental/Arial Italic.ttf" "/System/Library/Fonts/Supplemental/Arial Bold.ttf" <user>@<server>:~/phase-diagram-mapping/fonts/
```

When finished: `deactivate` (or just log out). Configs ending in `.local.yaml`, the data (with
the tables and maps saved next to it) and `output/` are never pushed.

**WSL note:** if the "server" is WSL on a Windows PC, SSH from the Mac needs an SSH server
running inside WSL plus port forwarding on Windows; on an ordinary Linux server plain `ssh` works.
