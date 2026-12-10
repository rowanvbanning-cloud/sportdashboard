"""Eén plek voor ophalen: User-Agent, time-out, herkansing en certificaten."""
import json
import os
import ssl
import sys
import time
import urllib.request

UA = "Mozilla/5.0 (compatible; sportdashboard/0.1; persoonlijk overzicht, elke 2 uur)"
_ctx = None


def _context():
    global _ctx
    if _ctx is None:
        _ctx = ssl.create_default_context()
        # De Python van python.org op macOS heeft geen eigen certificatenlijst.
        if sys.platform == "darwin" and os.path.exists("/etc/ssl/cert.pem"):
            _ctx.load_verify_locations("/etc/ssl/cert.pem")
    return _ctx


def get(url, data=None, pauze=0.3, pogingen=2):
    body = json.dumps(data).encode() if data is not None else None
    headers = {"User-Agent": UA}
    if body:
        headers["Content-Type"] = "application/json"
    for poging in range(pogingen):
        try:
            req = urllib.request.Request(url, data=body, headers=headers)
            with urllib.request.urlopen(req, timeout=30, context=_context()) as r:
                inhoud = r.read()
            time.sleep(pauze)
            return inhoud
        except Exception:
            if poging == pogingen - 1:
                raise
            time.sleep(3)


def get_json(url, data=None, **kw):
    return json.loads(get(url, data, **kw))


def get_text(url, **kw):
    return get(url, **kw).decode("utf-8", errors="replace")
