"""Serve Marginalia and refresh its snapshot from Apple Books."""
import argparse
from collections import defaultdict
from contextlib import closing
from functools import partial
from hashlib import sha256
from http.server import HTTPServer, SimpleHTTPRequestHandler
import json
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

DIST = Path(__file__).resolve().parent / "dist"
BOOKS_DATA = Path.home() / "Library/Containers/com.apple.iBooksX/Data/Documents"
HOST = "127.0.0.1"
PORT = 8765
ORIGIN = f"http://{HOST}:{PORT}"


def open_database(folder):
    files = list((BOOKS_DATA / folder).glob("*.sqlite"))
    if len(files) != 1:
        raise OSError(f"Expected one Apple Books database in {folder}, found {len(files)}")
    return closing(sqlite3.connect(files[0].as_uri() + "?mode=ro", uri=True))


def read_books():
    with open_database("BKLibrary") as library:
        metadata = {
            asset: (title, (author or "").strip())
            for asset, title, author in library.execute("""
                SELECT ZASSETID, ZTITLE, ZAUTHOR FROM ZBKLIBRARYASSET
                WHERE ZASSETID IS NOT NULL AND trim(ZTITLE) <> ''
                ORDER BY (coalesce(trim(ZAUTHOR), '') <> ''), Z_PK
            """)
        }
    with open_database("AEAnnotation") as annotations:
        rows = annotations.execute("""
            SELECT ZANNOTATIONASSETID, ZANNOTATIONSELECTEDTEXT, ZANNOTATIONNOTE,
                   date(ZANNOTATIONCREATIONDATE + 978307200, 'unixepoch')
            FROM ZAEANNOTATION
            WHERE coalesce(ZANNOTATIONDELETED, 0) = 0 AND ZANNOTATIONTYPE = 2
              AND trim(ZANNOTATIONSELECTEDTEXT) <> ''
            ORDER BY ZANNOTATIONCREATIONDATE, Z_PK
        """).fetchall()

    groups = {}
    occurrences = defaultdict(int)
    for asset, passage, note, date in rows:
        title, author = metadata.get(asset, (f"Unknown book ({asset or 'no asset ID'})", ""))
        book = groups.setdefault(asset, dict(title=title, author=author, highlights=[]))
        passage = "\n".join(passage.splitlines())
        # Match the Markdown import's IDs so refresh keeps favorites in this browser view.
        key = sha256(json.dumps([title, author, date, passage]).encode()).hexdigest()[:24]
        occurrences[key] += 1
        book["highlights"].append(dict(id=f"{key}-{occurrences[key]}", date=date or "",
                                       text=passage, note=note if note and note.strip() else ""))
    return sorted(groups.values(), key=lambda book: book["title"].casefold())


def save_snapshot(data):
    with NamedTemporaryFile(dir=DIST, delete=False) as output:
        temporary = Path(output.name)
        try:
            with output:
                output.write(b"window.books = " + data + b";\n")
            temporary.replace(DIST / "highlights.js")
        finally:
            temporary.unlink(missing_ok=True)


class Handler(SimpleHTTPRequestHandler):
    tailscale_url = None

    def allows_request(self, *, check_origin=False):
        host = self.headers.get("Host")
        local_host = f"{HOST}:{PORT}"
        allowed = {local_host: ORIGIN}
        if self.tailscale_url:
            allowed[urlsplit(self.tailscale_url).netloc] = self.tailscale_url
        if host not in allowed:
            return False
        if not check_origin:
            return True
        origin = self.headers.get("Origin")
        return origin == allowed[host] or (
            host == local_host and self.tailscale_url is not None and origin == self.tailscale_url
        )

    def do_POST(self):
        if self.path != "/refresh":
            self.send_error(404)
            return
        if (not self.allows_request(check_origin=True) or
                self.headers.get("X-Marginalia-Refresh") != "1"):
            self.send_error(403)
            return
        try:
            data = json.dumps(read_books()).encode()
            save_snapshot(data)
        except (OSError, sqlite3.Error) as error:
            self.log_error("Refresh failed: %s", error)
            self.send_error(500, "Could not read or save highlights")
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if not self.allows_request():
            self.send_error(403)
            return
        super().do_GET()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tailscale-url", help="HTTPS address printed by tailscale serve")
    args = parser.parse_args()
    if args.tailscale_url:
        url = urlsplit(args.tailscale_url)
        if (url.scheme != "https" or not url.hostname or not url.hostname.endswith(".ts.net")
                or url.username or url.password or url.path not in ("", "/") or url.query or url.fragment):
            parser.error("--tailscale-url must be the HTTPS .ts.net address printed by Serve")
        Handler.tailscale_url = f"https://{url.netloc}"
    with HTTPServer((HOST, PORT), partial(Handler, directory=str(DIST))) as server:
        print(f"Open {ORIGIN} in your browser. Press Ctrl+C to stop.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
