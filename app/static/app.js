const $ = (id) => document.getElementById(id);

const STARTER_SHELF = [
  { title: "Following the Trend", author: "Andreas F. Clenow", year: 2012, read: true },
  { title: "Advances in Financial Machine Learning", author: "Marcos López de Prado", year: 2018 },
  { title: "Inside the Black Box", author: "Rishi K. Narang", year: 2009, read: true },
  { title: "The Man Who Solved the Market", author: "Gregory Zuckerman", year: 2019, read: true },
  { title: "Fooled by Randomness", author: "Nassim Nicholas Taleb", year: 2001 },
  { title: "Flash Boys", author: "Michael Lewis", year: 2014, read: true },
];

/* ---------- Helpers ---------- */

async function api(path, { body, ...options } = {}) {
  const response = await fetch(path, {
    ...options,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body && JSON.stringify(body),
  });
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new Error(errorText(data, response.status));
  return data;
}

function errorText(data, status) {
  if (Array.isArray(data?.detail)) {
    return data.detail.map((e) => `${e.loc.at(-1)}: ${e.msg.replace("Value error, ", "")}`).join(". ");
  }
  return data?.detail ?? `The server answered ${status}. Try again.`;
}

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

function svg(tag, attributes, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

const percent = (value, sign = false) => {
  const text = `${Math.abs(value * 100).toFixed(1)}%`;
  if (text === "0.0%") return text;
  if (value < 0) return `−${text}`;
  return sign ? `+${text}` : text;
};
const decimal = (value) => value.toFixed(2).replace("-", "−");
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

let toastTimer;
function toast(message, action) {
  $("toast").replaceChildren(message);
  if (action) {
    const button = el("button", { type: "button", className: "quiet", textContent: action.label });
    button.onclick = () => {
      $("toast").hidden = true;
      action.run();
    };
    $("toast").append(button);
  }
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $("toast").hidden = true; }, 7000);
}

/* ---------- Pictures ---------- */

const line = (d, kind = "main") => svg("path", { class: kind, d });
const dot = (cx, cy) => svg("circle", { class: "dot", cx, cy, r: 6 });

const PICTURES = {
  crossover: () => [
    line("M4 64C70 60 150 48 236 30", "aux"),
    line("M4 80C50 86 82 80 112 53S186 10 236 8"),
    dot(112, 53),
  ],
  momentum: () => [
    ...[20, 60, 100, 140, 180].map((x, i) => line(`M${x} 88V${74 - i * 13}`, "aux")),
    line("M6 70L56 48L84 58L134 28L160 38L226 6"),
    line("M204 5H227V28"),
  ],
  reversion: () => [
    line("M4 45H236", "aux"),
    line("M4 45C24 5 44 5 64 45S104 85 124 45S164 5 184 45S224 85 236 52"),
    dot(94, 75),
    dot(212, 74),
  ],
  rings: () => [14, 28, 42].map((r) => svg("circle", { class: "main", cx: 120, cy: 45, r })),
  bars: () => [30, 66, 102, 138, 174, 210].map((x, i) => line(`M${x} 88V${[58, 30, 66, 12, 44, 24][i]}`)),
  steps: () => [line("M10 84H60V62H110V40H160V18H230")],
  candles: () => [40, 93, 146, 199].flatMap((x, i) => [
    line(`M${x} ${[16, 4, 22, 2][i]}V${[80, 62, 88, 54][i]}`),
    svg("rect", { class: "main", fill: i % 2 ? "currentColor" : "none", x: x - 13, y: [30, 18, 38, 12][i], width: 26, height: [34, 28, 34, 26][i] }),
  ]),
};

const picture = (kind) => svg("svg", { class: "picture", viewBox: "0 0 240 90", "aria-hidden": "true" }, ...PICTURES[kind]());

function cover(book, className = "") {
  const hash = [...book.title].reduce((sum, letter) => (sum * 271 + letter.codePointAt(0)) % 9973, 7);
  const cloth = ["cream", "brass", "rose", "sage", "wine"][hash % 5];
  const kind = strategyFor(book)?.id ?? ["rings", "bars", "steps", "candles"][Math.floor(hash / 5) % 4];
  return el("span", { className: `cover ${cloth} ${className}` },
    el("span", { className: "name", textContent: book.title }),
    picture(kind),
    el("span", { className: "writer", textContent: book.author }));
}

function lamp() {
  const stop = (offset, color, opacity = 1) => svg("stop", { offset, "stop-color": color, "stop-opacity": opacity });
  const drawing = svg("svg", { viewBox: "0 0 160 216", "aria-hidden": "true" },
    svg("defs", {},
      svg("linearGradient", { id: "beam", x1: 0, y1: 0, x2: 0, y2: 1 }, stop(0, "#ffe9ac", 0.6), stop(1, "#ffe9ac", 0)),
      svg("linearGradient", { id: "shade", x1: 0, y1: 0, x2: 0, y2: 1 }, stop(0, "#39b888"), stop(1, "#14704f"))),
    svg("path", { d: "M24 74H136L158 212H2Z", fill: "url(#beam)" }),
    svg("path", { d: "M80 30V200", stroke: "#e0b152", "stroke-width": 6 }),
    svg("path", { d: "M44 216C44 204 62 198 80 198S116 204 116 216Z", fill: "#e0b152" }),
    svg("path", { d: "M14 72C14 44 32 28 54 28H106C128 28 146 44 146 72Z", fill: "url(#shade)" }),
    svg("path", { d: "M32 58C36 46 46 39 58 38", fill: "none", stroke: "#c9f3df", "stroke-width": 4, "stroke-linecap": "round", opacity: 0.8 }),
    svg("path", { d: "M12 73H148", stroke: "#e0b152", "stroke-width": 5, "stroke-linecap": "round" }),
    svg("path", { d: "M114 76V112", stroke: "#e0b152", "stroke-width": 1.5 }),
    svg("circle", { cx: 114, cy: 115, r: 4, fill: "#e0b152" }));
  const item = el("li", { className: "lamp" }, drawing);
  item.setAttribute("aria-hidden", "true");
  return item;
}

/* ---------- Shelf ---------- */

let books = [];
let shelfLoaded = false;
let strategies = [];
let editing = null;

const sameTitle = (a, b) => a.trim().toLowerCase() === b.trim().toLowerCase();
const strategyFor = (book) => strategies.find((s) => sameTitle(s.book.title, book.title));
const fields = ({ title, author, year, read }) => ({ title, author, year: year ?? null, read: Boolean(read) });

async function loadShelf() {
  try {
    books = await api("/books");
    shelfLoaded = true;
    renderShelf();
  } catch (error) {
    showEmpty(`The shelf did not load. ${error.message}`, "Try again", loadShelf);
  }
}

function showEmpty(message, label, run) {
  const button = el("button", { type: "button", className: "button", textContent: label });
  button.onclick = async () => {
    button.disabled = true;
    await run();
    button.disabled = false;
  };
  $("empty").replaceChildren(el("p", { textContent: message }), button);
  $("empty").hidden = false;
}

function renderShelf() {
  $("shelf-count").textContent = books.length ? `${books.filter((b) => b.read).length} of ${books.length} read` : "";
  $("books").replaceChildren(...books.map(shelfBook), lamp());
  $("empty").hidden = true;
  if (!books.length) {
    showEmpty("The lamp is on, but there is nothing to read yet. Start with six favourites on trading, or add your own.", "Fill the shelf", fillShelf);
  }
  renderSource();
}

function shelfBook(book) {
  const front = cover(book, book.read ? "is-read" : "");
  if (book.read) front.append(el("span", { className: "ribbon" }));
  const label = `${book.title}, ${book.author}${book.year == null ? "" : `, ${book.year}`}`;
  const button = el("button", { type: "button", className: "spine", id: `book-${book.id}`, title: label }, front);
  button.setAttribute("aria-label", `${label}, ${book.read ? "read" : "not read"}. Edit`);
  button.onclick = () => openDialog(book);
  return el("li", {}, button);
}

async function addBook(book) {
  const saved = await api("/books", { method: "POST", body: fields(book) });
  books.push(saved);
  renderShelf();
}

async function saveBook(id, book) {
  const saved = await api(`/books/${id}`, { method: "PUT", body: fields(book) });
  books = books.map((b) => (b.id === id ? saved : b));
  renderShelf();
  $(`book-${id}`).focus({ preventScroll: true });
}

async function removeBook(book) {
  await api(`/books/${book.id}`, { method: "DELETE" });
  books = books.filter((b) => b.id !== book.id);
  renderShelf();
  toast(`Deleted ${book.title}`, {
    label: "Undo",
    run: () => addBook(book).catch((error) => toast(`Not restored. ${error.message}`)),
  });
}

async function fillShelf() {
  try {
    for (const book of STARTER_SHELF) await addBook(book);
  } catch (error) {
    toast(`Some books were not added. ${error.message}`);
  }
}

function openDialog(book = null) {
  editing = book;
  const form = $("book-form");
  form.reset();
  $("form-error").textContent = "";
  $("dialog-title").textContent = book ? "Edit book" : "Add a book";
  $("save").textContent = book ? "Save" : "Add book";
  $("delete").hidden = !book;
  form.elements.year.max = new Date().getFullYear();
  if (book) {
    form.elements.title.value = book.title;
    form.elements.author.value = book.author;
    form.elements.year.value = book.year ?? "";
    form.elements.read.checked = book.read;
  }
  $("book-dialog").showModal();
}

async function fromDialog(button, action) {
  button.disabled = true;
  try {
    await action();
    $("book-dialog").close();
  } catch (error) {
    $("form-error").textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

$("book-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const form = event.target.elements;
  form.title.value = form.title.value.trim();
  form.author.value = form.author.value.trim();
  const invalid = [form.title, form.author, form.year].find((input) => !input.checkValidity());
  if (invalid) {
    $("form-error").textContent = {
      title: "Enter a title.",
      author: "Enter an author.",
      year: `Enter a whole year from 0 to ${form.year.max}, or leave it empty.`,
    }[invalid.name];
    invalid.focus();
    return;
  }
  const book = {
    title: form.title.value,
    author: form.author.value,
    year: form.year.value === "" ? null : Number(form.year.value),
    read: form.read.checked,
  };
  fromDialog($("save"), async () => {
    await (editing ? saveBook(editing.id, book) : addBook(book));
    toast(`${editing ? "Saved" : "Added"} ${book.title}`);
  });
});

$("add").addEventListener("click", () => openDialog());
$("cancel").addEventListener("click", () => $("book-dialog").close());
$("delete").addEventListener("click", () => fromDialog($("delete"), () => removeBook(editing)));

/* ---------- Backtest ---------- */

const controls = $("controls").elements;
let seed = 7;
let result = null;
let request = null;
let debounce;

const currentStrategy = () => strategies.find((s) => s.id === controls.strategy?.value);

function readUrl() {
  const query = new URLSearchParams(location.search);
  for (const name of ["strategy", "market"]) {
    const input = [...controls[name]].find((i) => i.value === query.get(name));
    if (input) input.checked = true;
  }
  for (const name of ["lookback", "cost_bps"]) if (query.has(name)) controls[name].value = query.get(name);
  controls.allow_short.checked = query.get("allow_short") === "true";
  const wanted = query.get("seed") ?? "";
  if (/^\d{1,6}$/.test(wanted)) seed = Number(wanted);
}

function describeControls() {
  $("lookback-value").textContent = `${controls.lookback.value} days`;
  $("cost-value").textContent = `${(controls.cost_bps.value / 100).toFixed(2)}%`;
  $("seed").textContent = seed;
}

async function runBacktest({ animate = true } = {}) {
  clearTimeout(debounce);
  describeControls();
  const query = new URLSearchParams({
    strategy: controls.strategy.value,
    market: controls.market.value,
    seed,
    lookback: controls.lookback.value,
    cost_bps: controls.cost_bps.value,
    allow_short: controls.allow_short.checked,
  });
  request?.abort();
  request = new AbortController();
  $("result").setAttribute("aria-busy", "true");
  try {
    result = await api(`/backtest?${query}`, { signal: request.signal });
    history.replaceState(null, "", `?${query}${location.hash}`);
    renderResult();
    drawChart(animate);
  } catch (error) {
    if (error.name === "AbortError") return;
    $("verdict").textContent = `The test did not run. ${error.message}`;
  }
  $("result").setAttribute("aria-busy", "false");
}

function renderResult() {
  const { strategy_metrics: s, benchmark_metrics: b } = result;
  const gap = s.total_return - b.total_return;
  $("total").textContent = percent(s.total_return, true);
  $("total").className = s.total_return < 0 ? "total down" : "total";
  if (s.position_changes === 0) {
    $("verdict").textContent = "in three years. The signal never fired, so it never traded.";
  } else if (Math.abs(gap) < 0.0005) {
    $("verdict").textContent = "in three years, level with buy and hold";
  } else {
    $("verdict").replaceChildren(
      "in three years, ",
      el("b", { className: gap < 0 ? "down" : "", textContent: `${Math.abs(gap * 100).toFixed(1)} points` }),
      gap < 0 ? " behind buy and hold" : " ahead of buy and hold",
    );
  }

  const figures = [
    ["Return for risk", decimal(s.sharpe), decimal(b.sharpe), "Sharpe ratio"],
    ["Worst fall", percent(s.max_drawdown), percent(b.max_drawdown), "Maximum drawdown"],
    ["Time invested", percent(s.time_in_market), percent(b.time_in_market), "Share of days with an open position"],
  ];
  $("figures").replaceChildren(...figures.map(([name, value, versus, title]) =>
    el("div", { title },
      el("dt", { textContent: name }),
      el("dd", { className: "value", textContent: value }),
      el("dd", { className: "versus", textContent: `Buy and hold ${versus}` }))));
  renderSource();
}

function renderSource() {
  const strategy = currentStrategy();
  if (!strategy) return;
  const { book } = strategy;
  const text = el("div", {},
    el("p", { className: "label", textContent: "The idea comes from" }),
    el("p", { className: "title", textContent: book.title }),
    el("p", { className: "by", textContent: `${book.author}, ${book.year}` }));
  if (books.some((b) => sameTitle(b.title, book.title))) {
    text.append(el("p", { className: "owned", textContent: "On your shelf" }));
  } else if (shelfLoaded) {
    const add = el("button", { type: "button", className: "quiet", textContent: "Add to shelf" });
    add.onclick = async () => {
      add.disabled = true;
      try {
        await addBook(book);
        toast(`Added ${book.title}`);
      } catch (error) {
        add.disabled = false;
        toast(`Not added. ${error.message}`);
      }
    };
    text.append(add);
  }
  $("source").replaceChildren(cover(book, "thumb"), text);
}

/* ---------- Chart ---------- */

function niceStep(range) {
  const rough = range / 4;
  const power = 10 ** Math.floor(Math.log10(rough));
  return [1, 2, 2.5, 5, 10].map((m) => m * power).find((step) => step >= rough);
}

function drawChart(animate = false) {
  if (!result) return;
  const holder = $("chart");
  const { width, height } = holder.getBoundingClientRect();
  const { equity, benchmark, position, strategy_metrics: s, benchmark_metrics: b } = result;
  const last = equity.length - 1;
  const plotWidth = width - 58;
  const top = 8;
  const bottom = height - 28;

  const values = [...equity, ...benchmark];
  const low = Math.min(...values);
  const high = Math.max(...values);
  const step = niceStep(high - low);
  const x = (t) => (t / last) * plotWidth;
  const y = (value) => bottom - ((value - low) / (high - low)) * (bottom - top);
  const path = (curve) => curve.map((value, t) => `${t ? "L" : "M"}${x(t).toFixed(1)} ${y(value).toFixed(1)}`).join("");

  const root = svg("svg", {
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label":
      `Growth over three years. Strategy ${percent(s.total_return, true)}, buy and hold ${percent(b.total_return, true)}. ` +
      `Worst strategy fall ${percent(s.max_drawdown)}.`,
  }, svg("defs", {}, svg("linearGradient", { id: "under", x1: 0, y1: 0, x2: 0, y2: 1 },
    svg("stop", { offset: 0, "stop-color": "#e0b152", "stop-opacity": 0.32 }),
    svg("stop", { offset: 1, "stop-color": "#e0b152", "stop-opacity": 0 }))));

  for (let i = Math.ceil((low - 1) / step); 1 + i * step <= high; i += 1) {
    const level = y(1 + i * step);
    root.append(
      svg("line", { class: i === 0 ? "par" : "grid", x1: 0, x2: plotWidth, y1: level, y2: level }),
      svg("text", { x: plotWidth + 12, y: level + 4 }, percent(i * step, true).replace(".0%", "%")),
    );
  }
  for (let year = 0; year < 3; year += 1) {
    root.append(svg("text", { x: x((year * last) / 3), y: height - 4 }, `Year ${year + 1}`));
  }

  root.append(
    svg("path", { class: animate ? "fade" : "", fill: "url(#under)", d: `${path(equity)}L${x(last)} ${bottom}L0 ${bottom}Z` }),
    svg("path", { class: "hold", d: path(benchmark) }),
    svg("path", { class: animate ? "equity draw" : "equity", pathLength: 1, d: path(equity) }),
  );

  const cursor = svg("line", { class: "cursor", y1: top, y2: bottom, visibility: "hidden" });
  const point = svg("circle", { class: "dot", r: 7, visibility: "hidden" });
  root.append(cursor, point);
  holder.replaceChildren(root);

  const read = (t) => {
    const stance = { 1: "invested", 0: "in cash", "-1": "short" }[position[t]];
    $("readout").replaceChildren(
      el("span", { className: "key" }, "Strategy ", el("b", { textContent: percent(equity[t] - 1, true) })),
      el("span", { className: "key hold" }, "Buy and hold ", el("b", { textContent: percent(benchmark[t] - 1, true) })),
      el("span", { className: "when", textContent: `Day ${t}, ${stance}` }),
    );
  };
  read(last);

  root.addEventListener("pointermove", (event) => {
    const offset = event.clientX - root.getBoundingClientRect().left;
    const t = clamp(Math.round((offset / plotWidth) * last), 0, last);
    cursor.setAttribute("x1", x(t));
    cursor.setAttribute("x2", x(t));
    point.setAttribute("cx", x(t));
    point.setAttribute("cy", y(equity[t]));
    for (const mark of [cursor, point]) mark.setAttribute("visibility", "visible");
    read(t);
  });
  root.addEventListener("pointerleave", () => {
    for (const mark of [cursor, point]) mark.setAttribute("visibility", "hidden");
    read(last);
  });
}

/* ---------- Start ---------- */

$("controls").addEventListener("submit", (event) => event.preventDefault());
$("controls").addEventListener("input", (event) => {
  if (event.target.name === "strategy") controls.lookback.value = currentStrategy().default_lookback;
  if (event.target.type === "radio") {
    runBacktest();
    return;
  }
  describeControls();
  clearTimeout(debounce);
  debounce = setTimeout(() => runBacktest({ animate: false }), 120);
});
$("reroll").addEventListener("click", () => {
  seed = Math.floor(Math.random() * 1_000_000);
  runBacktest();
});

let chartWidth = 0;
new ResizeObserver(([entry]) => {
  if (entry.contentRect.width === chartWidth) return;
  chartWidth = entry.contentRect.width;
  drawChart();
}).observe($("chart"));

async function showRelease() {
  const { version, commit, environment, pod } = await api("/info");
  $("release").replaceChildren(
    el("b", { textContent: environment }),
    ` v${version}, build `,
    el("b", { textContent: commit.slice(0, 7) }),
    `, served by ${pod}`,
  );
  $("release").title = commit;
}

async function startBench() {
  try {
    strategies = await api("/strategies");
  } catch (error) {
    $("verdict").textContent = `The strategies did not load. ${error.message} Reload the page to try again.`;
    return;
  }
  $("strategies").append(...strategies.map((s, i) => el("label", { className: "strategy" },
    el("input", { type: "radio", name: "strategy", value: s.id, checked: i === 0 }),
    el("div", { className: "strategy-card" },
      picture(s.id),
      el("p", { className: "name", textContent: s.name }),
      el("p", { className: "rule", textContent: s.rule })))));
  readUrl();
  await runBacktest();
}

showRelease().catch(() => { $("release").textContent = "Release unknown"; });
startBench().then(loadShelf);
