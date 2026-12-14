"""totoro pipeline: APN -> offline QField project (parcel, lidar contours, hillshade, imagery, survey forms).

Run with the Python that ships with QGIS:
  Windows:  qgis-python.cmd pipeline.py run --apn 027-310-011-000 --county shasta
  Linux:    ./qgis-python.sh pipeline.py run --apn 027-310-011-000 --county shasta

Commands
  run       full pipeline: parcel -> site data -> new project -> add site -> scrub
  parcel    fetch the parcel outline only         (data/<name>/parcel.geojson)
  prep      build site data for a fetched parcel  (data/<name>/*)
  build     create an empty survey project        (projects/<name>/)
  add-site  add prepared site data to a project
  scrub     strip the local username QGIS writes into .qgz files (run before every commit)
  check     verify a project (layers load, relative paths, scrubbed, auto elevation matches the DEM)
  counties  list the county parcel services this pipeline knows
"""
import argparse
import glob
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from totoro import say  # noqa: E402


def site_name(county, apn):
    return f"{county}_{''.join(c for c in apn if c.isdigit())}"


def cmd_counties(a):
    from totoro.parcels import load_counties
    for k, v in load_counties().items():
        say(f"  {k:10s} {v['name']:22s} field {v['field']} ({v['apn_format']})  {v['url']}")


def cmd_parcel(a):
    from totoro.parcels import save_parcel
    from totoro.parcels import find
    county = a.county or find(a.apn)[0]
    name = a.name or site_name(county, a.apn)
    return save_parcel(a.apn, os.path.join(ROOT, "data", name), county), name


def cmd_prep(a):
    from totoro.site import prepare
    return prepare(os.path.abspath(a.site_dir), a.dem_buffer, a.imagery_margin)


def cmd_build(a):
    from totoro.qgisenv import start_qgis
    from totoro.project import build
    start_qgis()
    if os.path.exists(os.path.join(a.project_dir, "field_survey.gpkg")):
        raise SystemExit(f"{a.project_dir} already has survey data; pick another folder")
    say(f"  project: {build(a.project_dir)}")


def cmd_add_site(a):
    from totoro.qgisenv import start_qgis
    from totoro.addsite import add
    start_qgis()
    say(f"  site added: {add(a.project_dir, a.site_dir, a.label)}")


def cmd_scrub(a):
    from totoro.scrub import scrub
    files = a.files or glob.glob(os.path.join(ROOT, "projects", "*", "*.qgz"))
    for f in files:
        say(f"  scrubbed {scrub(f)}")


def cmd_check(a):
    from totoro.qgisenv import start_qgis
    from totoro.check import check
    start_qgis()
    problems = check(os.path.abspath(a.project_dir))
    for p in problems:
        say(f"  PROBLEM: {p}")
    say("check passed" if not problems else f"check FAILED ({len(problems)} problem(s))")
    if problems:
        raise SystemExit(1)


def cmd_run(a):
    from totoro.parcels import find, formatted, save_parcel
    from totoro.site import prepare
    from totoro.qgisenv import start_qgis
    from totoro.project import build
    from totoro.addsite import add
    from totoro.scrub import scrub

    say("1/5 parcel")
    county = a.county or find(a.apn)[0]
    name = a.name or site_name(county, a.apn)
    site_dir = os.path.join(ROOT, "data", name)
    project_dir = os.path.join(ROOT, "projects", name)
    if os.path.exists(project_dir):
        raise SystemExit(f"{project_dir} already exists (it may hold field data). Use --name for a new one, "
                         "or delete that folder yourself if it is safe to.")
    save_parcel(a.apn, site_dir, county)
    say("2/5 site data (lidar, contours, hillshade, imagery)")
    prepare(site_dir, a.dem_buffer, a.imagery_margin)
    say("3/5 survey project")
    start_qgis()
    build(project_dir)
    say("4/5 add site to project")
    qgz = add(project_dir, site_dir, formatted(a.apn, "dashed"))
    say("5/5 scrub")
    scrub(qgz)
    say(f"done: {qgz}\n  copy the folder {project_dir} to the phone and open it in QField")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def site_args(sp):
        sp.add_argument("--dem-buffer", type=int, default=500, help="metres of lidar around the parcel (500)")
        sp.add_argument("--imagery-margin", type=int, default=750,
                        help="extra metres of imagery beyond the lidar area (750)")

    r = sub.add_parser("run", help="full pipeline")
    r.add_argument("--apn", required=True)
    r.add_argument("--county", help="county key (see 'counties'); required if the APN exists in several")
    r.add_argument("--name", help="folder name under data/ and projects/ (default <county>_<apn digits>)")
    site_args(r)
    r.set_defaults(fn=cmd_run)

    s = sub.add_parser("parcel", help="fetch parcel outline")
    s.add_argument("--apn", required=True)
    s.add_argument("--county")
    s.add_argument("--name")
    s.set_defaults(fn=cmd_parcel)

    s = sub.add_parser("prep", help="build site data")
    s.add_argument("site_dir")
    site_args(s)
    s.set_defaults(fn=cmd_prep)

    s = sub.add_parser("build", help="empty survey project")
    s.add_argument("project_dir")
    s.set_defaults(fn=cmd_build)

    s = sub.add_parser("add-site", help="add site data to a project")
    s.add_argument("project_dir")
    s.add_argument("site_dir")
    s.add_argument("label", help="shown in the layer list and title, e.g. the APN")
    s.set_defaults(fn=cmd_add_site)

    s = sub.add_parser("scrub", help="strip username from .qgz files")
    s.add_argument("files", nargs="*", help="default: projects/*/*.qgz")
    s.set_defaults(fn=cmd_scrub)

    s = sub.add_parser("check", help="verify a built project")
    s.add_argument("project_dir")
    s.set_defaults(fn=cmd_check)

    sub.add_parser("counties", help="list known county services").set_defaults(fn=cmd_counties)

    a = p.parse_args(argv)
    try:
        a.fn(a)
    finally:
        if a.cmd in ("run", "build", "add-site", "check"):
            from totoro.qgisenv import stop_qgis
            stop_qgis()


if __name__ == "__main__":
    main()
