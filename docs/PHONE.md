# Getting projects onto the phone, and searching them

**First time:** ask the user which app they want, explain the trade-off in two lines, and follow that section:

| | QField + QFieldCloud (recommended) | ArcGIS Field Maps |
|---|---|---|
| Cost | free Community plan (100 MB cloud storage) | needs an ArcGIS Online **Creator** account (~$100/yr "Personal Use", or work/school account) |
| Uses this repo's project as is | yes: upload the `projects/<name>/` folder | no: only the GeoPackage layers move; forms, styles and imagery are redone in ArcGIS |
| Ready in this repo | `tools/cloud.py` | not built yet: build it with them if they choose this |

Without any account, the project still works: zip `projects/<name>/`, put it on OneDrive / Google Drive / iCloud,
open the zip on the phone with QField ("QField for QGIS"). Edits then live only on the phone.

## Credential rules (both apps)
- **The user types passwords, never you.** Never ask them to paste a password, token or API key into the chat,
  never put one in a file in this repo, never print one. If they paste one anyway: say so plainly, have them log
  out / revoke it and log in again (and change the password on the website if the password itself was pasted).
- Credentials live in **Windows Credential Manager** (via Python `keyring`), outside the repo. Logins that ask
  for a password run in **their own PowerShell window**, not through you: tell them the exact command and wait.
- Sign up with **email + password**, not "Sign in with Google/Apple": the scripts need a password login.

## A. QField + QFieldCloud
Needs `uv` (see `docs/SETUP_WINDOWS.md`, step 7, first bullet).
1. They sign up at https://app.qfield.cloud/accounts/signup/ (email + password). Free, no card.
2. They log in once, **in their own PowerShell window**: `cd totoro` then `uv run tools\cloud.py login`.
   Username, then password (nothing shows while typing). Expected: "Logged in as ... Token saved in Windows
   Credential Manager". You can confirm without seeing secrets: `uv run tools/cloud.py list`.
3. Upload (you may run this): **close QGIS first**, then `uv run tools/cloud.py upload projects/<name>`.
   It creates a private cloud project named after the folder, uploads changed files only, and packages it.
4. Phone: QField → **QFieldCloud projects** → log in with the same account → tap the project → it downloads,
   then works offline. To send field data back: the cloud button in the side menu → "Synchronize".
5. **Data-loss rule:** after the first upload the **cloud** copy of `field_survey.gpkg` holds the phone's data.
   `cloud.py` never re-uploads that file; do not work around that. To get the field data onto the PC:
   `uv run tools/cloud.py download <name> downloads/<name>_<date>` (makes a **new** folder; it refuses to write
   into `projects/`). Never pass a password or token on a command line.
6. Limits and errors: 100 MB includes old file versions and phone photos (delete old versions on
   app.qfield.cloud → project → Files). "401"/"invalid token": tokens expire (about monthly), so they run
   `login` again. Packaging failed: app.qfield.cloud → project → Jobs shows the log. QFieldCloud runs QGIS 3.44
   while the project is saved by 4.4: do one real upload + open on the phone before relying on it, and note the
   result in `.local/notes.md`.
7. `uv run tools/cloud.py logout` expires the token and removes it from Credential Manager.

## B. ArcGIS Field Maps (only if they choose it)
Before building anything, confirm their account can publish: after the profile step below, the user type must
be `creatorUT` or higher (`viewerUT` / `fieldWorkerUT` cannot publish). A free ArcGIS Location Platform
(developer) account does **not** include Field Maps.
1. Credential profile, typed by **them** in their own PowerShell window (stores the password in Credential
   Manager; later scripts use `GIS(profile="fieldmaps")` with no password):
   `uv run --python 3.13 --with arcgis python -c "from getpass import getpass; from arcgis.gis import GIS; g = GIS('https://www.arcgis.com', input('ArcGIS username: '), getpass('ArcGIS password (hidden): '), profile='fieldmaps'); print(g.users.me.username, g.users.me.userLicenseTypeId)"`
   Check (safe for you to run): `uv run --python 3.13 --with arcgis python -c "from arcgis.gis import GIS; print(GIS(profile='fieldmaps').users.me.username)"`
2. Then build `tools/arcgis_publish.py` together, step by step (plan first, they approve): publish the project's
   GeoPackages as hosted feature layers (arcgis 2.4: `gis.content.folders` + `Folder.add(...).result()` +
   `item.publish()`), keep survey layers and reference layers (parcel, contours) in **separate** hosted layers,
   enable sync + editing on survey layers, make a web map on the World Imagery basemap, and turn on search
   (web map `applicationProperties.viewing.search`, or Field Maps Designer → App settings → Search: parcel by
   `apn`, observations by `name`/`category`). Offline: map item → Settings → Offline, or "Add offline area" in
   the app. Never `publish(overwrite=True)` a layer that holds phone data.
3. Read `Esri/arcgis-python-api` and `Esri/field-maps-scripts` samples (see `docs/REFERENCES.md`) before writing
   code. Our GeoTIFFs do not carry over; Esri's World Imagery replaces them.

## Searching on the phone (QField)
Tap the magnifier (top right), type at least 3 characters. The project is set up so that:
- the **parcel** is found by its APN, with or without dashes (`027-310-011`, `027310011`);
- **observations, lines, areas, tracks** are found by name or category (e.g. `hazard`);
- contours, imagery and the DEM are left out so results stay short; photo paths are not searchable.
- `f <text>` searches every field of the selected layer; coordinates like `40.856, -121.931` jump there.
