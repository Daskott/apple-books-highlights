"""Rebuild the local data bundle from the Markdown export."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

project = Path(__file__).resolve().parent
source = Path(sys.argv[1]) if len(sys.argv) > 1 else project.parent / "apple-books-highlights.md"
text = source.read_text(encoding="utf-8")
books = []
ids = {}
for section in re.split(r"(?m)^## ", text)[1:]:
    title, _, content = section.partition("\n")
    author, *entries = re.split(r"(?m)^\*\*(\d{4}-\d{2}-\d{2}) \(UTC\)\*\*\n", content)
    highlights = []
    for date, entry in zip(entries[::2], entries[1::2]):
        quote, _, note = entry.strip("\n").partition("\n\n**Note**\n\n")
        lines = quote.splitlines()
        if not lines or any(not line.startswith("> ") for line in lines):
            raise ValueError(f"Unexpected highlight formatting in {title}")
        passage = "\n".join(line[2:] for line in lines)
        key = sha256(json.dumps([title, author.strip(), date, passage]).encode()).hexdigest()[:24]
        ids[key] = ids.get(key, 0) + 1
        highlights.append(dict(id=f"{key}-{ids[key]}", date=date, text=passage, note=note))
    books.append(dict(title=title, author=author.strip(), highlights=highlights))

count = sum(len(book["highlights"]) for book in books)
summary = re.search(r"(?m)^([\d,]+) highlights across (\d+) book records\.$", text)
if not summary or (count, len(books)) != (int(summary[1].replace(",", "")), int(summary[2])):
    raise ValueError("Imported counts differ from the export summary")
(project / "dist/highlights.js").write_text(
    "window.books = " + json.dumps(books, ensure_ascii=True) + ";\n", encoding="utf-8"
)
print(f"Imported {count} highlights from {len(books)} books.")
