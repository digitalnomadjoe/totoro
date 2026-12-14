# Setup on Windows (checklist)

Claude: walk through this in order, one item at a time. Check first (`--version`) and skip what is already
installed. Installers, browser logins and anything with a password are done **by the user**: tell them exactly
what to type or click, then wait.

**Shells.** The user types in **PowerShell** (Start → "Terminal"), not as Administrator. Claude Code runs its own
commands in **Git Bash** once Git is installed. Same command, different spelling:

| | PowerShell (user) | Git Bash (Claude's shell) |
|---|---|---|
| run the pipeline | `.\qgis-python.cmd pipeline.py ...` | `./qgis-python.cmd pipeline.py ...` |
| paths | `projects\test_quick` | `projects/test_quick` |
| set a variable for this window | `$env:NAME = "value"` | `export NAME='value'` |

**After every install**, the new command only exists in *new* windows. If Claude installed something from inside
its session, ask the user to type `/exit`, open a new PowerShell window, `cd` back into `totoro`, run `claude`
again, and then check. Claude Code also only picks up Git Bash when it starts.

1. **Git for Windows**: `winget install --id Git.Git -e --source winget` → new window → `git --version`.
   Then the name/email for commits (shown publicly on GitHub; their GitHub *no-reply* address keeps a personal
   email private): `git config --global user.name "Name"`, `git config --global user.email "..."`.
2. **Claude Code**: `irm https://claude.ai/install.ps1 | iex` → new window → `claude --version`.
   Needs a Claude Pro (or higher) plan or an Anthropic Console account; first run opens the browser to sign in.
3. **GitHub CLI**: `winget install --id GitHub.cli --source winget` → new window → `gh auth login`
   (GitHub.com → HTTPS → Yes → Login with a web browser). Then `gh repo clone digitalnomadjoe/totoro`, `cd totoro`.
   To push changes: the owner adds them as a collaborator, or they `gh repo fork` and open pull requests.
4. **QGIS 4.4** (desktop map app + the Python/GDAL the pipeline runs on): download the Windows MSI from
   https://qgis.org/download/ and install (~2 GB, slow). Check in Git Bash:
   `./qgis-python.cmd -c "from qgis.core import Qgis; print(Qgis.version())"`. The launcher prints which QGIS it
   used; to pin one, set `TOTORO_QGIS_PYTHON` to its `bin\python-qgis*.bat` (syntax per shell: see the top of
   `qgis-python.cmd`).
5. **QField** on the phone: "QField for QGIS" in the App Store or Google Play. Then follow `docs/PHONE.md` to get
   projects onto the phone (choose QField or ArcGIS Field Maps there).
6. **First pipeline run** (proves everything works, ~1 min):
   `./qgis-python.cmd pipeline.py run --apn 027-310-011-000 --county shasta --name test_quick` then
   `./qgis-python.cmd pipeline.py check projects/test_quick`. Names starting with `test_` are git-ignored.
7. **Optional: MemPalace** (free, local memory for Claude across sessions; github.com/MemPalace/mempalace):
   - `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"` → new window
   - `uv tool install mempalace` (if `mempalace` is then not found: `uv tool update-shell`, new window). If it
     fails compiling chromadb: install "Microsoft C++ Build Tools", retry.
   - in `totoro`: `mempalace init . --yes --no-llm --auto-mine` (first run downloads a ~80 MB model; data stays
     in `%USERPROFILE%\.mempalace`). It writes `mempalace.yaml`/`entities.json` here: git-ignored, keep it so.
   - connect it (recommended on a Pro plan, tools only): `claude mcp add --scope user mempalace -- mempalace-mcp`.
     Check: `claude mcp list` shows it Connected. (The MemPalace *plugin* adds auto-save hooks that make Claude
     take extra turns every 15 messages and before compacting: skip it unless usage limits are not a concern.)
8. **Optional: Node.js** (only for the three.js viewer idea): `winget install OpenJS.NodeJS.LTS` → new window →
   `node --version` and `npm --version`. If PowerShell says "running scripts is disabled", run once:
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` (or use `npm.cmd` / `npx.cmd`).
