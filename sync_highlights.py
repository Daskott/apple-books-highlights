"""Export highlights from Apple Books and send them to the homelab."""
from datetime import datetime
import json
import sqlite3
import subprocess
import sys

from serve import DIST, read_books, save_snapshot

# "apps-sync" is defined in ~/.ssh/config, so no addresses are stored here.
# The restricted key needs a folder here: "./" is the only one it can write to.
DESTINATION = "apps-sync:./"


def main():
    destination = sys.argv[1] if len(sys.argv) > 1 else DESTINATION
    books = read_books()
    count = sum(len(book["highlights"]) for book in books)
    if not count:
        raise ValueError("Apple Books returned no highlights, so nothing was sent")
    save_snapshot(json.dumps(books).encode())
    subprocess.run([
        "/usr/bin/rsync",
        "--checksum",             # send only if the contents changed
        "--perms", "--chmod=u=rw,go=r",  # let the web server read the file
        "-e", "ssh -o BatchMode=yes -o ConnectTimeout=10",  # never wait for a password
        str(DIST / "highlights.js"), destination,
    ], check=True, timeout=120)
    print(f"Synced {count} highlights from {len(books)} books.")


if __name__ == "__main__":
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), end=" ")
    try:
        main()
    except (OSError, ValueError, sqlite3.Error, subprocess.SubprocessError) as error:
        sys.exit(f"Sync failed: {error}")
