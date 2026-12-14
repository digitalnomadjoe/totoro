# /// script
# requires-python = ">=3.10"
# dependencies = ["qfieldcloud-sdk>=0.19", "keyring>=25"]
# ///
"""QFieldCloud helper: put a totoro project on the phone (runs with uv, NOT with QGIS's Python).

    uv run tools\\cloud.py login                    # once, typed by YOU in your own PowerShell window
    uv run tools\\cloud.py upload projects\\<name>   # create a private cloud project if needed, upload, package
    uv run tools\\cloud.py list                     # your cloud projects
    uv run tools\\cloud.py download <name> <folder>  # copy the cloud project (with phone data) to a NEW folder
    uv run tools\\cloud.py logout                   # expire the token and forget it

The token is kept in Windows Credential Manager (service "qfieldcloud"), never in the repo and never printed.
field_survey.gpkg is uploaded only the first time: after that the cloud copy holds the data collected on the
phone, and re-uploading the PC copy would overwrite it. See docs/PHONE.md.
"""
import argparse, getpass, os, sys, time
from pathlib import Path

import keyring
from qfieldcloud_sdk import sdk

URL = os.environ.get("QFIELDCLOUD_URL", "https://app.qfield.cloud/api/v1/")
SERVICE, KEY = "qfieldcloud", "token"
FIELD_DATA = "field_survey.gpkg"  # collected on the phone: upload once, never overwrite
SKIP_SUFFIXES = (".aux.xml", ".gpkg-journal", ".gpkg-wal", ".gpkg-shm")  # QGIS/GDAL side files: waste quota


def client():
    tok = os.environ.get("QFIELDCLOUD_TOKEN") or keyring.get_password(SERVICE, KEY)
    if not tok:
        sys.exit("Not logged in. Open your own PowerShell window, cd into totoro, and run: uv run tools\\cloud.py login")
    return sdk.Client(url=URL, token=tok)


def login(_):
    if not sys.stdin.isatty():
        sys.exit("Run this yourself in a PowerShell window (it asks for your password).")
    user = input("QFieldCloud username or email: ").strip()
    pw = getpass.getpass("QFieldCloud password (typing stays hidden): ")
    data = sdk.Client(url=URL).login(user, pw)
    keyring.set_password(SERVICE, KEY, data["token"])
    print(f"Logged in as {data['username']}. Token saved in Windows Credential Manager ('{SERVICE}').")


def logout(_):
    try:
        client().logout()
    except Exception as e:  # expired token: still forget it locally
        print(f"(server logout skipped: {e})")
    try:
        keyring.delete_password(SERVICE, KEY)
    except keyring.errors.PasswordDeleteError:
        pass
    print("Logged out; token removed from Credential Manager.")


def list_(_):
    for p in client().list_projects():
        print(f"{p['id']}  {p['owner']}/{p['name']}  {'public' if p['is_public'] else 'private'}")


def upload(a):
    folder = Path(a.folder).resolve()
    if not (folder / "field_survey.qgz").exists():
        sys.exit(f"{folder} has no field_survey.qgz; give a projects\\<name> folder")
    if list(folder.rglob("*.gpkg-wal")) or list(folder.rglob("*.gpkg-shm")):
        sys.exit("A .gpkg-wal file is present: close QGIS first, then retry.")
    name = a.name or folder.name
    c = client()
    proj = next((p for p in c.list_projects() if p["name"] == name), None)
    if proj is None:
        proj = c.create_project(name, description="field map (totoro)", is_public=False)
        print(f"Created private project {name}")
    pid = proj["id"]
    remote = {f["name"]: f.get("md5sum") for f in c.list_remote_files(pid)}
    files = c.list_local_files(str(folder), "*")  # skips dot-files and *~, puts .qgz last
    for f in files:
        if f["name"].endswith(SKIP_SUFFIXES):
            continue
        if f["name"] == FIELD_DATA and FIELD_DATA in remote:
            print(f"  keep cloud {FIELD_DATA} (holds phone data; not overwritten)")
            continue
        if remote.get(f["name"]) == sdk.calc_etag(f["absolute_filename"]):
            continue  # unchanged: no new version, no quota used
        print(f"  upload {f['name']}")
        c.upload_file(pid, sdk.FileTransferType.PROJECT, Path(f["absolute_filename"]), Path(f["name"]), True)
    # The server hands back an unfinished job (e.g. the automatic process_projectfile run after an upload)
    # instead of starting a new one, so wait for it and ask again until a *package* job has finished.
    st, job = "not started", {}
    for _ in range(4):
        job = c.job_trigger(pid, sdk.JobTypes.PACKAGE, force=True)
        for _ in range(120):
            st = c.job_status(job["id"])["status"]
            if st in ("finished", "failed", "stopped"):
                break
            time.sleep(5)
        if job.get("type") == "package" or st != "finished":
            break
    if job.get("type") != "package":
        st = f"no package job ran (last job: {job.get('type')}, {st})"
    print(f"Packaging: {st}. On the phone: QField > QFieldCloud projects > {name}")
    if st != "finished":
        sys.exit("Packaging did not finish; open the project on app.qfield.cloud > Jobs for the log.")


def download(a):
    """Copy a cloud project, including the data collected on the phone, into a NEW folder outside projects/."""
    dest = Path(a.folder).resolve()
    repo_projects = (Path(__file__).resolve().parent.parent / "projects").resolve()
    if dest.exists():
        sys.exit(f"{dest} already exists; give a new folder name (this never overwrites anything)")
    if repo_projects == dest or repo_projects in dest.parents:
        sys.exit("Download outside projects/ (e.g. downloads\\<name>), so the PC copy is never overwritten")
    c = client()
    proj = next((p for p in c.list_projects() if p["name"] == a.name), None)
    if proj is None:
        sys.exit(f"No cloud project called {a.name!r}; see: uv run tools\\cloud.py list")
    c.download_project(proj["id"], str(dest), throw_on_error=True, show_progress=True)
    print(f"Downloaded {a.name} to {dest}. Open {dest / 'field_survey.qgz'} in QGIS to see the field data.")


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
sub = ap.add_subparsers(dest="cmd", required=True)
sub.add_parser("login").set_defaults(fn=login)
sub.add_parser("logout").set_defaults(fn=logout)
sub.add_parser("list").set_defaults(fn=list_)
u = sub.add_parser("upload")
u.add_argument("folder")
u.add_argument("--name", help="cloud project name (default: folder name)")
u.set_defaults(fn=upload)
d = sub.add_parser("download")
d.add_argument("name", help="cloud project name (see: list)")
d.add_argument("folder", help="NEW folder to create, outside projects/")
d.set_defaults(fn=download)
a = ap.parse_args()
a.fn(a)
