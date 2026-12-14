"""Remove the local username / author that QGIS stamps into a .qgz on every save.
Usage: python3 scrub_qgz.py projects/field_survey/field_survey.qgz   (run before committing)"""
import re, sys, zipfile, shutil, tempfile
for path in sys.argv[1:]:
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".qgz").name
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename.endswith(".qgs"):
                s = data.decode("utf-8")
                s = re.sub(r'saveUser="[^"]*"', 'saveUser=""', s)
                s = re.sub(r'saveUserFull="[^"]*"', 'saveUserFull=""', s)
                s = re.sub(r"<author>[^<]*</author>", "<author></author>", s)
                data = s.encode("utf-8")
            zout.writestr(item, data)
    shutil.move(tmp, path)
    print("scrubbed", path)
