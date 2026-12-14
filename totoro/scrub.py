"""Remove the local username / author that QGIS stamps into a .qgz on every save (run before committing).
Plain Python, no QGIS needed: python pipeline.py scrub, or python -m totoro.scrub <file.qgz> ..."""
import os
import re
import sys
import tempfile
import zipfile


def scrub(path):
    fd, tmp = tempfile.mkstemp(suffix=".qgz", dir=os.path.dirname(os.path.abspath(path)))
    os.close(fd)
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
    os.replace(tmp, path)
    return path


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print("scrubbed", scrub(p))
