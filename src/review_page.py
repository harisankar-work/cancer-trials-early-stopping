"""Review the drafted labels in a browser, on this computer only.

    python -m src.review_page      then open http://localhost:8766

Answers go straight into `your_labels` in reports/reason_labels.csv and `your_label`
in reports/relevance_review.csv. The drafts are never changed. Ctrl+C stops it.
"""
import argparse
import csv
import io
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from .config import REPORTS
from .reasons import GROUPS, classify

RELEVANCE = ["cancer_treatment", "cancer_supportive_or_prevention", "benign", "unrelated"]
FILES = {"reasons": ("reason_labels.csv", "your_labels", GROUPS),
         "recheck": ("reason_labels.csv", "your_labels", GROUPS),  # only where the rules disagree with the draft
         "relevance": ("relevance_review.csv", "your_label", RELEVANCE)}
LOCK = Lock()


def read(folder, kind):
    text = (Path(folder) / FILES[kind][0]).read_text(encoding="utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text, newline="")))
    for r in rows:
        r.setdefault("your_note", "")
        if kind != "relevance":
            r.setdefault("rechecked", "")
    return rows


def shown(folder, kind):
    """Rows for one tab. Compared with the draft, so the list stays the same as answers change."""
    rows = read(folder, kind)
    if kind == "recheck":
        rows = [r for r in rows if set(classify(r["reason"])) != set(r["draft_labels"].split("; "))]
    return rows


def save(folder, kind, nct_id, labels, note):
    """Change one row. The file is replaced in one step, so a crash cannot leave half a file."""
    name, column, allowed = FILES[kind]
    if not isinstance(labels, list) or not set(labels) <= set(allowed) or (kind == "relevance" and len(labels) > 1):
        raise ValueError("unknown label")
    if not isinstance(note, str) or len(note) > 500:
        raise ValueError("the note is too long")
    with LOCK:
        rows = read(folder, kind)
        row = next((r for r in rows if r["nct_id"] == nct_id), None)
        if row is None:
            raise ValueError("unknown trial")
        row[column] = "; ".join(g for g in allowed if g in labels)
        row["your_note"] = " ".join(note.split())
        if kind == "recheck":
            row["rechecked"] = "yes" if labels else ""
        path = Path(folder) / name
        temp = path.with_suffix(".tmp")
        with open(temp, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        try:
            os.replace(temp, path)
        except PermissionError:
            temp.unlink()
            raise
    return row


def make_server(folder, port):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, body, kind="application/json"):
            data = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def is_local(self):
            """Refuse requests that other websites could send to this page."""
            hosts = {f"{h}:{self.server.server_port}" for h in ("localhost", "127.0.0.1")}
            origin = self.headers.get("Origin")
            return self.headers.get("Host") in hosts and (origin is None or origin.removeprefix("http://") in hosts)

        def do_GET(self):
            if not self.is_local():
                return self.reply(403, "{}")
            if self.path == "/":
                return self.reply(200, Path(__file__).with_suffix(".html").read_text(encoding="utf-8"), "text/html")
            if self.path == "/data":
                return self.reply(200, json.dumps({k: shown(folder, k) for k in FILES}))
            self.reply(404, "{}")

        def do_POST(self):
            body = self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 10_000))
            if not self.is_local() or self.headers.get("Content-Type") != "application/json":
                return self.reply(403, "{}")
            try:
                q = json.loads(body)
                self.reply(200, json.dumps(save(folder, q["kind"], q["nct_id"], q["labels"], q["note"])))
            except PermissionError:
                self.reply(409, json.dumps({"error": "Not saved. Close the label file in Excel, then try again."}))
            except (ValueError, KeyError, TypeError) as e:
                self.reply(400, json.dumps({"error": f"Not saved: {e}"}))

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--port", type=int, default=8766)
    a.add_argument("--folder", default=REPORTS, help="folder with the two label files")
    a = a.parse_args()
    print(f"Open http://localhost:{a.port}   Ctrl+C stops it.", flush=True)
    make_server(a.folder, a.port).serve_forever()
