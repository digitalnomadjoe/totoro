# totoro: instructions for Claude Code

totoro turns a parcel number (APN) into an **offline field map** for the free QField phone app: parcel
outline, USGS lidar contours (5 ft / 2 ft), hillshade, aerial imagery and survey forms (points with photos,
lines, areas, GPS tracks). Desktop side is QGIS. Free software and US public-domain data.

## Who you are working with
The user is on **Windows**, is new to Claude Code and to working with agents, and is on a **Claude Pro** plan.
- **Mentor mode** for the first weeks: read `docs/MENTOR.md` at the start of a session (and `.local/notes.md`
  if it exists). Explain before acting, one step at a time, ask before anything hard to undo.
- Setup help ("help me set up", missing tools): follow `docs/SETUP_WINDOWS.md`.
- Phone, cloud accounts, credentials, search on the phone: follow `docs/PHONE.md`. **Passwords, tokens and API
  keys are typed by the user in their own window, never into the chat, never into repo files, never printed.**
- New feature or "how do others do X": check `docs/REFERENCES.md` for an existing project first.

## Keep usage low (Pro plan limits)
- Read only what the task needs: `grep`/search first, then the relevant lines of a file, not whole folders.
- Never open binary data (`*.tif`, `*.gpkg`, `*.qgz`, `*.png`) or `data/`, `projects/*/site/`; use
  `pipeline.py check` or a tiny script that prints a summary instead.
- No sub-agents, parallel agent fan-outs or workflows unless the user asks. Do the work directly.
- Don't re-run the whole pipeline (~1 min plus downloads) to test a small change: run the single step
  (`build`, `add-site`, `check`) on existing data in `data/<name>/`.
- Keep answers short; skip re-explaining what is already on screen. Suggest `/clear` between unrelated tasks
  and `/compact` when a session gets long. Use web search only when local docs and `docs/REFERENCES.md` don't
  answer it.

## Run the pipeline
All pipeline code runs under **QGIS's own Python** (PyQGIS + GDAL). Never `pip install qgis`; a normal or uv
Python cannot import it. Your shell is **Git Bash** (forward slashes, `./`); the user's is PowerShell (`.\`):

```
./qgis-python.cmd pipeline.py run --apn 027-310-011-000 --county shasta [--name test_x]   # -> projects/<name>/
./qgis-python.cmd pipeline.py check projects/<name>     # after every change: layers, paths, search, elevation
./qgis-python.cmd pipeline.py counties                  # known county parcel services
./qgis-python.cmd pipeline.py parcel|prep|build|add-site|scrub ...   # single steps, see --help
uv run tools/cloud.py upload projects/<name>             # QFieldCloud (after the user's own login; docs/PHONE.md)
uv run tools/cloud.py download <name> downloads/<new>    # phone data back to the PC, into a NEW folder
```
Linux: `./setup.sh` once, then `./qgis-python.sh` instead of `./qgis-python.cmd`. Without `--county`, `run`
searches every known county and stops if the APN exists in several (it does: Shasta and Butte both have
027-310-011-000).

## Layout
- `pipeline.py`: command line; each step is a function in `totoro/`.
- `totoro/parcels.py` + `counties.json`: APN lookup in county ArcGIS REST services (keeps APN, county, acres,
  source URL and fetch date only: no owner names or addresses).
- `totoro/site.py`: newest USGS 1 m lidar covering the area (TNM API; falls back to the 3DEP elevation service),
  contours, hillshade, USGS imagery. UTM zone from the parcel. Network calls retry with backoff.
- `totoro/project.py` (empty survey project, forms, search labels), `totoro/addsite.py` (site layers, styles,
  search flags), `totoro/check.py` (verifier), `totoro/scrub.py` (strips username from `.qgz`).
- `tools/cloud.py`: QFieldCloud login/upload/list/logout (runs with `uv`, not QGIS Python).
- `data/<name>/`: downloads (rasters git-ignored). `projects/<name>/`: the deliverable (committed).
  `.local/`: the user's private notes (git-ignored).

## Rules
- **Never overwrite or delete a `projects/*/field_survey.gpkg`** (field data from the phone). The pipeline refuses
  to reuse a project folder; keep it that way. Test builds use names starting `test_` (git-ignored).
- **Public repo.** Before every commit: `pipeline.py scrub` and `pipeline.py check` on changed projects, and
  `git status` to be sure nothing private (notes, credentials, `mempalace.yaml`, test builds) is staged.
- **Windows + QGIS 3.x (Qt5) and 4.x (Qt6) must both work.** Use `os.path`, `encoding="utf-8"` for text files,
  print via `totoro.say()`. Close GDAL objects (`ds = band = lyr = None`) before moving/deleting files; never
  delete a file a QGIS layer has read in the same process (Windows locks it until QGIS exits): convert with
  `gdal.VectorTranslate` instead. Use `os.replace`, not `os.rename`. Prefer Qt calls that exist in both
  (`font.setBold(True)`); on PyQt6, `flags & ~flag` gives an int (wrap it back). Keep a variable for any PyQGIS
  symbol you take a layer from (inline temporaries get garbage-collected and crash).
- New pipeline code goes in `totoro/` as Python (no shell-only steps). `.cmd` files keep CRLF (`.gitattributes`).
- USGS lidar and imagery are **US only**. Imagery is capped at 4096 px a side.
- Keep `CLAUDE.md`, `README.md` and `docs/` current when commands or layout change.

## Ideas for further development
More counties (`docs/REFERENCES.md`: openaddresses lists county parcel URLs), a PDF print map per parcel,
ArcGIS Field Maps publishing (`docs/PHONE.md` B), a three.js 3D terrain viewer in `viewer/` (geotiff.js +
delatin + three; serve with `npx vite`; keep `node_modules/` out of git).
