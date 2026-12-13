"""Connection helper for the inspection fixture database.

All connection settings come from environment variables and are never printed:
  PGHOST / PGPORT / PGUSER / PGPASSWORD / PGDATABASE
or a single CLAWHUNT_PG_DSN.  Every log line only shows the masked form
postgresql+psycopg://***@***:<port>/***.
"""
import os
import sys
import time

import psycopg

REQUIRED_ENV = ("PGHOST", "PGPORT", "PGUSER", "PGPASSWORD", "PGDATABASE")


def masked_dsn():
    port = os.environ.get("PGPORT", "5432")
    return "postgresql+psycopg://***@***:%s/***" % port


def _settings():
    if os.environ.get("CLAWHUNT_PG_DSN"):
        return {"conninfo": os.environ["CLAWHUNT_PG_DSN"]}
    missing = [k for k in REQUIRED_ENV if not os.environ.get(k)]
    if missing:
        raise SystemExit("missing env: " + ", ".join(missing) + " (see README / .env.example)")
    return {
        "host": os.environ["PGHOST"],
        "port": int(os.environ["PGPORT"]),
        "user": os.environ["PGUSER"],
        "password": os.environ["PGPASSWORD"],
        "dbname": os.environ["PGDATABASE"],
    }


def connect(schema=None, read_only=False, retries=4, timeout=10):
    """Open a connection; retry a few times because the fixture host is remote."""
    kw = dict(_settings())
    if schema:
        kw["options"] = "-c search_path=%s" % schema
    last = None
    for attempt in range(retries):
        try:
            conn = psycopg.connect(connect_timeout=timeout, **kw)
            break
        except Exception as exc:  # noqa: BLE001 - transient network
            last = exc
            if attempt == retries - 1:
                raise SystemExit("database unreachable after %d attempts: %s" % (retries, type(exc).__name__))
            time.sleep(2 * (attempt + 1))
    conn.read_only = read_only
    return conn


def mask(text):
    """Strip anything that looks like credentials or a host from free text."""
    import re
    text = re.sub(r"(postgresql(?:\+psycopg)?://)[^@\s]+@", r"\1***@", text)
    text = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", "***", text)
    return text


class _Tee:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, data):
        for stream in self.streams:
            try:
                stream.write(data)
            except Exception:  # noqa: BLE001 - interpreter shutdown
                pass

    def flush(self):
        for stream in self.streams:
            try:
                stream.flush()
            except Exception:  # noqa: BLE001 - interpreter shutdown
                pass

    def isatty(self):
        return False


def tee(path):
    """Duplicate stdout into a UTF-8 log file so evidence keeps the exact console text."""
    import atexit
    handle = open(path, "w", encoding="utf-8", newline="\n")
    original = sys.stdout
    sys.stdout = _Tee(original, handle)

    def _close():
        sys.stdout = original
        try:
            handle.flush()
            handle.close()
        except Exception:  # noqa: BLE001
            pass

    atexit.register(_close)
    return handle


def ensure_utf8_stdout():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001 - old runtimes
        pass
