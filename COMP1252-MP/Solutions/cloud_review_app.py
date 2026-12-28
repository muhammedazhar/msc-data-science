#!/usr/bin/env python3
"""Local, single-reviewer Sentinel-2 annotation workspace."""

import argparse
import csv
import io
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
import threading
from urllib.parse import urlsplit
import webbrowser
import zipfile

import cloud_fonts
import score_cloud_review as benchmark
from cloud_review_db import CLASSES, EMPTY, UNCERTAIN, Labels, Conflict
from prepare_cloud_review import DEFAULT, MODES, SIZE, data, folder, require

STATIC = Path(__file__).with_name("cloud_review")
ASSETS = {
    "/": (STATIC / "index.html", "text/html"),
    "/app.js": (STATIC / "app.js", "text/javascript"),
    "/icon.svg": (STATIC / "icon.svg", "image/svg+xml"),
    "/style.css": (STATIC / "style.css", "text/css"),
    "/fonts/typography.css": (cloud_fonts.CSS, "text/css"),
    "/fonts/OFL.txt": (cloud_fonts.LICENCE, "text/plain"),
    **{"/fonts/" + font.name: (font, "font/woff2") for font in cloud_fonts.FONTS},
}
JSON = "application/json"
BINARY = "application/octet-stream"


def encode(value):
    return json.dumps(value, allow_nan=False).encode()


def archive(rows, packet, state, masks, result):
    from PIL import Image

    colours = [0]*768
    for i, rgb in enumerate(((103, 214, 162), (225, 236, 252), (103, 186, 255), (180, 151, 254))):
        colours[3*i:3*i+3] = rgb
    colours[3*UNCERTAIN:3*UNCERTAIN+3] = (244, 187, 102)
    buffer = io.BytesIO()
    codes = {**dict(enumerate(CLASSES)), UNCERTAIN: "uncertain", EMPTY: "unlabelled"}
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as out:
        out.writestr("manifest.json", encode(dict(packet=packet, codes=codes, size=SIZE,
                     resolution_m=10, rows=rows, **state)))
        for row in rows:
            key = row["id"]
            image = Image.frombytes("P", (SIZE, SIZE), masks[key])
            image.putpalette(colours)
            with out.open(key+".png", "w") as handle:
                image.save(handle, format="PNG", transparency=EMPTY)
            out.writestr(key+".pgw", f"10\n0\n0\n-10\n{row['west']+5}\n{row['north']-5}\n")
        if result:
            out.writestr("scores.json", encode(result))
            text = io.StringIO()
            writer = csv.writer(text)
            writer.writerow(["observation", "site", "date", "scored", "model", "class",
                             "tp", "fp", "fn", "tn", "support", "precision", "recall", "f1", "iou", "accuracy"])
            for r in [dict(result, id="ALL", site="", date=""), *result["records"]]:
                for name, values in r["models"].items():
                    for label, scores in {"cloud": values["cloud"], **values.get("classes", {})}.items():
                        writer.writerow([r["id"], r["site"], r["date"], r["scored"], name, label,
                                         *[scores[k] for k in ("tp", "fp", "fn", "tn", "support", "precision",
                                                              "recall", "f1", "iou", "accuracy")]])
            out.writestr("scores.csv", text.getvalue())
    return buffer.getvalue()


class Review:
    def __init__(self, root):
        self.root = root
        self.rows, self.packet = benchmark.packet_info(root)
        self.db = Labels(root, self.rows, self.packet)
        self.images = {(r["id"], mode): folder(root, i//8+1) / (r["id"]+"-"+mode+".png")
                       for i, r in enumerate(self.rows) for mode in MODES}

    def results(self, frozen):
        if not frozen:
            raise Conflict("Finish and lock the human review before scoring")
        path = self.root / "benchmark/scores.json"
        if not path.exists():
            return None
        meta = data.json_read(path.with_name("metadata.json"))
        require(meta["scores"] == data.digest(path), "Score file has changed")
        report = data.json_read(path)
        require(report["packet"] == self.packet and report["frozen"] == frozen, "Wrong score file")
        return report

    def get(self, path):
        if path in ASSETS:
            file, mime = ASSETS[path]
            return mime, file.read_bytes()
        if path == "/api/session":
            state = self.db.state()
            report = self.results(state["frozen"]) if state["frozen"] else None
            return JSON, encode(dict(rows=self.rows, packet=self.packet, size=SIZE, **state, scores=report))
        if path == "/api/export":
            state, masks = self.db.snapshot()
            result = self.results(state["frozen"]) if state["frozen"] else None
            return "application/zip", archive(self.rows, self.packet, state, masks, result)
        parts = path.strip("/").split("/")
        if len(parts) == 4 and parts[:2] == ["api", "image"]:
            image = self.images.get(tuple(parts[2:]))
            if image:
                return "image/png", image.read_bytes()
        if len(parts) == 3 and parts[:2] == ["api", "labels"]:
            v, done, mask = self.db.get(parts[2])
            return BINARY, v.to_bytes(4, "big")+bytes([done])+mask
        if len(parts) == 4 and parts[:2] == ["api", "prediction"]:
            name, key = parts[2:]
            require(name in benchmark.MODELS and key in self.db.ids, "Unknown model or observation")
            state, _ = self.db.snapshot(require_frozen=True)
            require(self.results(state["frozen"]) is not None, "Run the benchmark first")
            return BINARY, (self.root / "private" / name / (key+".bin")).read_bytes()
        raise FileNotFoundError

    def post(self, path, body, headers):
        if headers.get("X-Packet") != self.packet:
            raise Conflict("This tab is connected to a different packet. Reload.")
        if path.startswith("/api/labels/"):
            require(headers.get("X-Reviewed") in ("0", "1"), "Invalid review state")
            return self.db.save(path.split("/")[-1], int(headers.get("X-Version", "-1")),
                                body, headers["X-Reviewed"] == "1")
        if path == "/api/lock":
            return {"frozen": self.db.freeze(body.decode("ascii"))}
        if path == "/api/benchmark":
            state, _ = self.db.snapshot(require_frozen=True)
            if self.results(state["frozen"]) is None:
                worker = [sys.executable, "-B", benchmark.__file__, "--root", str(self.root)]
                result = subprocess.run(worker, timeout=320, check=False)
                if result.returncode:
                    raise Conflict("Scoring stopped. Labels are locked and safe. Check the terminal and retry.")
            return self.results(state["frozen"])
        raise FileNotFoundError


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.respond(False)

    def do_POST(self):
        self.respond(True)

    def respond(self, writing):
        self.connection.settimeout(15)
        status, mime = 200, JSON
        host = f"127.0.0.1:{self.server.server_port}"
        try:
            if self.headers.get("Host") != host or self.headers.get("Origin", "http://"+host) != "http://"+host:
                self.send_error(403)
                return
            path = urlsplit(self.path).path
            app = self.server.review
            with self.server.serial:
                if writing:
                    require(self.headers.get("Origin") == "http://"+host, "Local requests only")
                    length = int(self.headers.get("Content-Length", "-1"))
                    require(0 <= length <= SIZE*SIZE, "Invalid length")
                    body = self.rfile.read(length)
                    require(len(body) == length, "Truncated request")
                    payload = encode(app.post(path, body, self.headers))
                else:
                    mime, payload = app.get(path)
        except Conflict as error:
            status, payload = 409, encode({"error": str(error)})
        except ValueError as error:
            status, payload = 400, encode({"error": str(error)})
        except FileNotFoundError:
            status, payload = 404, encode({"error": "Unavailable resource"})
        except Exception:
            status, payload = 500, encode({"error": "Local operation failed. Check the terminal."})
            import traceback
            traceback.print_exc()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        self.send_header("Cache-Control", "private, max-age=3600" if mime == "image/png" else "no-store")
        if mime == "application/zip":
            self.send_header("Content-Disposition", 'attachment; filename="ukraine-cloud-labels.zip"')
        self.end_headers()
        self.wfile.write(payload)

    def log_request(self, code="-", size="-"):
        pass


def serve(review, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.review = review
    server.serial = threading.Lock()
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    os.nice(10)
    with serve(Review(args.root.resolve()), args.port) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Cloud review ready at {url}  (Ctrl+C to stop)", flush=True)
        if args.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
