"""totoro: offline QField field-map pipeline (parcel -> lidar contours + imagery -> QField project).

Every module runs under the Python that ships with QGIS (PyQGIS + GDAL), on Windows, macOS and Linux.
"""
import json
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "totoro-fieldmap/1.0 (+https://github.com/digitalnomadjoe/totoro)"


def http_get(url, params=None, timeout=120, attempts=5):
    """GET a URL (optionally with query params) and return the raw bytes. Public GIS services often have
    short outages (502/503/504, timeouts), so retry with backoff: 5, 10, 20, 40 s."""
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for i in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or i == attempts - 1:
                raise RuntimeError(f"{urllib.parse.urlsplit(url).netloc} answered HTTP {e.code} ({e.reason}). "
                                   "If this keeps happening the service is down: try again later.") from e
            why = f"HTTP {e.code}"
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as e:
            if i == attempts - 1:
                raise RuntimeError(f"could not reach {urllib.parse.urlsplit(url).netloc}: {e}. "
                                   "Check the internet connection, or try again later.") from e
            why = type(e).__name__
        wait = 5 * 2 ** i
        say(f"  {urllib.parse.urlsplit(url).netloc}: {why}, retrying in {wait} s ({i + 2}/{attempts})")
        time.sleep(wait)


def http_json(url, params=None, timeout=120, attempts=3):
    """GET JSON. Some services answer 200 with an error body or broken JSON during hiccups: retry those too."""
    for i in range(attempts):
        try:
            data = json.loads(http_get(url, params, timeout).decode("utf-8"))
            if isinstance(data, dict) and "error" in data:
                raise ValueError(f"service error: {data['error']}")
            return data
        except ValueError as e:  # includes json.JSONDecodeError
            if i == attempts - 1:
                raise RuntimeError(f"{urllib.parse.urlsplit(url).netloc} gave a bad answer ({e}). "
                                   "Try again later.") from e
            say(f"  {urllib.parse.urlsplit(url).netloc}: bad answer, retrying in {5 * (i + 1)} s")
            time.sleep(5 * (i + 1))


def say(msg):
    """Print without crashing on consoles that can't encode a character (Windows cp1252)."""
    enc = sys.stdout.encoding or "utf-8"
    print(str(msg).encode(enc, errors="replace").decode(enc), flush=True)
