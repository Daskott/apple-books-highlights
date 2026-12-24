# Marginalia

Open `dist/index.html` in your browser. The site works offline and requires no server, accounts, or dependencies.

Search across passages, notes, titles, and authors. Choose a book to narrow the search, or open **With notes** to see annotated highlights. **Surprise me** draws from your current results. **Save** keeps a favorite in this browser where local storage is available. Keep using the same browser and file location to access your saved highlights.

## Refresh from Apple Books

In Terminal, start the local server:

```sh
cd ~/Desktop/playground/apple-books-viewer
python3 serve.py
```

Open http://127.0.0.1:8765 in your browser and click **Refresh** after making new highlights. Leave Terminal running while you use the button. The server listens on this Mac only and reads the Apple Books databases in read-only mode. The refreshed snapshot is also available when you open the HTML file directly.

Favorites are stored by the browser separately for the direct file and localhost addresses.

## Rebuild from a Markdown export

Run `python3 import_highlights.py` from this project to rebuild the data from the Markdown export one directory up. You can also pass the path to another export in the same format.
