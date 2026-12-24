"use strict";

const byId = id => document.getElementById(id);
const titles = { all: "Your highlights", saved: "Saved highlights", notes: "Highlights with notes" };
let books = [];
let highlights = [];
let bookButtons = [];
const storageKey = "marginalia-saved-v1";
let saved = new Set();
try {
  saved = new Set(JSON.parse(localStorage.getItem(storageKey) || "[]"));
} catch {
  // The library remains usable when browser storage is unavailable.
}

const query = byId("query");
const sort = byId("sort");
const results = byId("results");
const more = byId("more");
const random = byId("random");
const pageSize = 30;
let view = "all";
let bookIndex = null;
let limit = pageSize;
let matches = [];
let terms = [];
let toastTimer;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function announce(text) {
  const toast = byId("toast");
  toast.textContent = text;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toast.textContent = ""; }, 2500);
}

function selectView(next, index = null) {
  view = next;
  bookIndex = index;
  query.value = "";
  update();
  window.scrollTo(0, 0);
}

function loadLibrary(nextBooks) {
  const selected = books[bookIndex];
  books = nextBooks;
  highlights = books.flatMap((book, index) => book.highlights.map(item => ({
    ...item,
    book: index,
    search: [book.title, book.author, item.text, item.note].join(" ").toLowerCase()
  })));
  if (selected) {
    bookIndex = books.findIndex(book => book.title === selected.title && book.author === selected.author);
    if (bookIndex === -1) {
      view = "all";
      bookIndex = null;
    }
  }
  bookButtons = books.map((book, index) => {
    const button = element("button");
    button.append(element("span", book.title), element("span", book.highlights.length));
    button.addEventListener("click", () => selectView("book", index));
    return button;
  });
  byId("books").replaceChildren(...bookButtons);
  byId("book-count").textContent = books.length;
  update();
}

if (matchMedia("(max-width: 730px)").matches) byId("shelf").open = false;

const viewButtons = [...byId("views").querySelectorAll("button")];
for (const button of viewButtons) {
  button.addEventListener("click", () => selectView(button.dataset.view));
}

function decorate(node, content) {
  if (!terms.length) {
    node.textContent = content;
    return;
  }
  const escaped = terms.map(term => term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const pattern = new RegExp(escaped.join("|"), "gi");
  let offset = 0;
  for (const match of content.matchAll(pattern)) {
    node.append(content.slice(offset, match.index), element("mark", match[0]));
    offset = match.index + match[0].length;
  }
  node.append(content.slice(offset));
}

function toggleSaved(item) {
  if (saved.has(item.id)) saved.delete(item.id);
  else saved.add(item.id);

  let persisted = true;
  try {
    localStorage.setItem(storageKey, JSON.stringify([...saved]));
  } catch {
    persisted = false;
  }

  if (view === "saved" && !saved.has(item.id)) {
    update({ reset: false });
    viewButtons.find(candidate => candidate.dataset.view === "saved").focus();
  } else {
    document.querySelectorAll(`[data-save-id="${item.id}"]`).forEach(candidate => showSavedState(candidate, item.id));
  }
  if (!persisted) announce("Saved highlights will reset when you close this page.");
}

function showSavedState(button, id) {
  button.textContent = saved.has(id) ? "Saved" : "Save";
  button.setAttribute("aria-pressed", String(saved.has(id)));
}

async function copyHighlight(item) {
  const book = books[item.book];
  const attribution = [book.title, book.author].filter(Boolean).join(" · ");
  try {
    await navigator.clipboard.writeText(`${item.text}\n\n— ${attribution}`);
    announce("Highlight copied");
  } catch {
    announce("Clipboard unavailable. Select the passage to copy it.");
  }
}

function card(item) {
  const book = books[item.book];
  const article = element("article");
  const head = element("div", undefined, "card-head");
  const title = element("button", undefined, "card-book");
  decorate(title, book.title);
  title.addEventListener("click", () => selectView("book", item.book));
  const actions = element("div", undefined, "actions");
  const save = element("button");
  save.dataset.saveId = item.id;
  showSavedState(save, item.id);
  save.addEventListener("click", () => toggleSaved(item));
  const copy = element("button", "Copy");
  copy.addEventListener("click", () => copyHighlight(item));
  actions.append(save, copy);
  head.append(title, actions);

  const quote = element("blockquote");
  decorate(quote, item.text);
  article.append(head, quote);
  if (item.note) {
    const note = element("p", undefined, "note");
    decorate(note, item.note);
    article.append(note);
  }
  const time = element("time", item.date);
  time.dateTime = item.date;
  article.append(time);
  return article;
}

function update({ reset = true } = {}) {
  byId("surprise")?.remove();
  if (reset) limit = pageSize;
  terms = [...new Set(query.value.trim().toLowerCase().split(/\s+/).filter(Boolean))];
  matches = highlights.filter(item =>
    (view !== "book" || item.book === bookIndex) &&
    (view !== "saved" || saved.has(item.id)) &&
    (view !== "notes" || item.note) &&
    terms.every(term => item.search.includes(term))
  );
  matches.sort((a, b) => {
    if (sort.value === "old") return a.date.localeCompare(b.date);
    if (sort.value === "book") return books[a.book].title.localeCompare(books[b.book].title);
    return b.date.localeCompare(a.date);
  });
  const book = books[bookIndex];
  byId("heading").textContent = book ? book.title : titles[view];
  byId("subtitle").textContent = book ? book.author : `${highlights.length.toLocaleString()} highlights from ${books.length} books`;
  byId("subtitle").hidden = book && !book.author;
  for (const button of viewButtons) button.setAttribute("aria-current", String(button.dataset.view === view));
  bookButtons.forEach((button, index) => button.setAttribute("aria-current", String(index === bookIndex)));
  results.replaceChildren();
  if (!matches.length) {
    const message = view === "saved" && !terms.length
      ? "Save a highlight to find it here."
      : "No matching highlights.";
    results.append(element("p", message));
  }
  renderMore(0);
  random.disabled = matches.length === 0;
}

function renderMore(start) {
  results.append(...matches.slice(start, limit).map(card));
  more.hidden = limit >= matches.length;
  const count = matches.length.toLocaleString();
  byId("result-count").textContent = more.hidden
    ? `${count} ${matches.length === 1 ? "highlight" : "highlights"}`
    : `Showing ${limit} of ${count} highlights`;
}

query.addEventListener("input", () => update());
sort.addEventListener("change", () => update());
more.addEventListener("click", () => {
  const previous = limit;
  limit += pageSize;
  renderMore(previous);
  results.children[previous].querySelector("button").focus();
});
random.addEventListener("click", () => {
  const item = matches[Math.floor(Math.random() * matches.length)];
  byId("surprise")?.remove();
  const sample = card(item);
  sample.id = "surprise";
  results.before(sample);
  sample.querySelector("button").focus();
});

const refresh = byId("refresh");
refresh.addEventListener("click", async () => {
  if (location.protocol === "file:") {
    byId("refresh-help").hidden = false;
    return;
  }
  refresh.disabled = true;
  refresh.textContent = "Refreshing…";
  try {
    const response = await fetch("/refresh", {
      method: "POST",
      headers: { "X-Marginalia-Refresh": "1" }
    });
    if (!response.ok) throw new Error("Refresh failed");
    loadLibrary(await response.json());
    announce(`Refreshed · ${highlights.length.toLocaleString()} highlights in ${books.length} books`);
  } catch {
    announce("Couldn’t refresh. Check the local server in Terminal.");
  } finally {
    refresh.disabled = false;
    refresh.textContent = "Refresh";
  }
});
loadLibrary(window.books);
