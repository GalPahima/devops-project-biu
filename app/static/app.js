const $ = (id) => document.getElementById(id);

const STARTER_SHELF = [
  { title: "Following the Trend", author: "Andreas F. Clenow", year: 2012, read: true },
  { title: "Advances in Financial Machine Learning", author: "Marcos López de Prado", year: 2018 },
  { title: "Inside the Black Box", author: "Rishi K. Narang", year: 2009, read: true },
  { title: "The Man Who Solved the Market", author: "Gregory Zuckerman", year: 2019, read: true },
  { title: "Fooled by Randomness", author: "Nassim Nicholas Taleb", year: 2001 },
  { title: "Flash Boys", author: "Michael Lewis", year: 2014, read: true },
  { title: "Reminiscences of a Stock Operator", author: "Edwin Lefèvre", year: 1923 },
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

function svg(tag, attributes, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  if (text !== undefined) node.textContent = text;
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
    const run = () => {
      $("toast").hidden = true;
      action.run();
    };
    $("toast").append(el("button", { type: "button", className: "text-button", textContent: action.label, onclick: run }));
  }
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $("toast").hidden = true; }, 7000);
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
  const children = [el("p", { textContent: message })];
  if (label) {
    const button = el("button", { type: "button", className: "button", textContent: label });
    button.onclick = async () => {
      button.disabled = true;
      await run();
      button.disabled = false;
    };
    children.push(button);
  }
  $("empty").replaceChildren(...children);
  $("empty").hidden = false;
}

function renderShelf() {
  const filter = document.querySelector("[name=filter]:checked").value;
  const shown = books.filter((b) => filter === "all" || b.read === (filter === "read"));

  $("shelf-count").textContent = books.length ? `${books.filter((b) => b.read).length} of ${books.length} read` : "";
  $("books").replaceChildren(...shown.map(bookRow));
  $("empty").hidden = true;
  if (!books.length) {
    showEmpty(
      "Nothing on the shelf yet. Add your own first book, or start with seven well-known ones on trading.",
      "Load a starter shelf",
      loadStarterShelf,
    );
  } else if (!shown.length) {
    showEmpty(filter === "read" ? "You have not finished any of these yet." : "You have read everything here.");
  }
  renderSource();
}

function bookRow(book) {
  const read = el("input", { type: "checkbox", id: `read-${book.id}`, checked: book.read });
  read.onchange = () => setRead(book, read);
  read.setAttribute("aria-label", `Read: ${book.title}`);

  const byline = book.year == null ? book.author : `${book.author}, ${book.year}`;
  const detail = el("div", {},
    el("p", { className: "title", textContent: book.title }),
    el("p", { className: "by", textContent: byline }));
  const strategy = strategyFor(book);
  if (strategy) {
    const test = el("button", { type: "button", className: "text-button test", textContent: `Test ${strategy.name.toLowerCase()}` });
    test.onclick = () => {
      selectStrategy(strategy.id);
      $("bench").scrollIntoView();
    };
    detail.append(test);
  }

  const edit = el("button", { type: "button", className: "text-button", textContent: "Edit" });
  edit.onclick = () => openDialog(book);
  edit.setAttribute("aria-label", `Edit ${book.title}`);
  const remove = el("button", { type: "button", className: "text-button", textContent: "Delete" });
  remove.onclick = () => removeBook(book, remove);
  remove.setAttribute("aria-label", `Delete ${book.title}`);
  return el("li", { className: "book" }, read, detail, el("div", { className: "book-actions" }, edit, remove));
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
}

async function setRead(book, input) {
  input.disabled = true;
  try {
    await saveBook(book.id, { ...book, read: input.checked });
  } catch (error) {
    renderShelf();
    toast(`Not saved. ${error.message}`);
  }
  $(`read-${book.id}`)?.focus({ preventScroll: true });
}

async function removeBook(book, button) {
  button.disabled = true;
  try {
    await api(`/books/${book.id}`, { method: "DELETE" });
  } catch (error) {
    button.disabled = false;
    toast(`Not deleted. ${error.message}`);
    return;
  }
  books = books.filter((b) => b.id !== book.id);
  renderShelf();
  toast(`Deleted ${book.title}`, {
    label: "Undo",
    run: () => addBook(book).catch((error) => toast(`Not restored. ${error.message}`)),
  });
}

async function loadStarterShelf() {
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
  $("save").textContent = book ? "Save changes" : "Add book";
  form.elements.year.max = new Date().getFullYear();
  if (book) {
    form.elements.title.value = book.title;
    form.elements.author.value = book.author;
    form.elements.year.value = book.year ?? "";
    form.elements.read.checked = book.read;
  }
  $("book-dialog").showModal();
}

$("book-form").addEventListener("submit", async (event) => {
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
  $("save").disabled = true;
  try {
    await (editing ? saveBook(editing.id, book) : addBook(book));
    $("book-dialog").close();
    toast(`${editing ? "Saved" : "Added"} ${book.title}`);
  } catch (error) {
    $("form-error").textContent = error.message;
  } finally {
    $("save").disabled = false;
  }
});

$("add").addEventListener("click", () => openDialog());
$("cancel").addEventListener("click", () => $("book-dialog").close());
document.querySelectorAll("[name=filter]").forEach((input) => input.addEventListener("change", renderShelf));

/* ---------- Backtest ---------- */

const controls = $("controls").elements;
let seed = 7;
let result = null;
let request = null;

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

function selectStrategy(id) {
  controls.strategy.value = id;
  controls.lookback.value = currentStrategy().default_lookback;
  runBacktest();
}

function describeControls() {
  $("lookback-value").textContent = `${controls.lookback.value} days`;
  $("cost-value").textContent = `${controls.cost_bps.value} bps`;
  $("rule").textContent = currentStrategy().rule;
  $("seed").textContent = seed;
}

async function runBacktest() {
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
  } catch (error) {
    if (error.name === "AbortError") return;
    $("verdict").textContent = "The backtest did not run";
    $("verdict").className = "";
    $("verdict-detail").textContent = `${error.message} The chart below shows the last result.`;
  }
  $("result").setAttribute("aria-busy", "false");
}

function renderResult() {
  const { strategy_metrics: s, benchmark_metrics: b, params } = result;
  const gap = s.total_return - b.total_return;
  const points = `${Math.abs(gap * 100).toFixed(1)} points`;
  const trades = `${s.position_changes} position change${s.position_changes === 1 ? "" : "s"}`;

  if (s.position_changes === 0) {
    $("verdict").textContent = "No signal, no trades";
    $("verdict").className = "";
  } else {
    $("verdict").textContent = gap >= 0 ? `Beat buy and hold by ${points}` : `Trailed buy and hold by ${points}`;
    $("verdict").className = gap >= 0 ? "gain" : "loss";
  }
  $("verdict-detail").textContent =
    `${percent(s.total_return, true)} against ${percent(b.total_return, true)} over three simulated years, ` +
    `with ${trades} at ${params.cost_bps} bps each.`;

  const rows = [
    ["Total return", percent(s.total_return, true), percent(b.total_return, true)],
    ["Annual return", percent(s.annual_return, true), percent(b.annual_return, true)],
    ["Volatility", percent(s.volatility), percent(b.volatility)],
    ["Sharpe ratio", decimal(s.sharpe), decimal(b.sharpe)],
    ["Worst drawdown", percent(s.max_drawdown), percent(b.max_drawdown)],
    ["Time in market", percent(s.time_in_market), percent(b.time_in_market)],
  ];
  $("metrics").replaceChildren(...rows.map(([name, ...values]) =>
    el("tr", {}, el("th", { scope: "row", textContent: name }), ...values.map((value) => el("td", { textContent: value })))));
  renderSource();
  drawChart();
}

function renderSource() {
  const strategy = currentStrategy();
  if (!strategy) return;
  const { book } = strategy;
  const children = [
    el("p", { textContent: "The idea comes from" }),
    el("p", { className: "title", textContent: book.title }),
    el("p", { textContent: `${book.author}, ${book.year}` }),
  ];
  if (books.some((b) => sameTitle(b.title, book.title))) {
    children.push(el("p", { className: "owned", textContent: "On your shelf" }));
  } else if (shelfLoaded) {
    const add = el("button", { type: "button", className: "button", textContent: "Add to shelf" });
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
    children.push(add);
  }
  $("source").replaceChildren(...children);
}

/* ---------- Chart ---------- */

function niceStep(range) {
  const rough = range / 5;
  const power = 10 ** Math.floor(Math.log10(rough));
  return [1, 2, 2.5, 5, 10].map((m) => m * power).find((step) => step >= rough);
}

function drawdowns(curve) {
  let peak = curve[0];
  return curve.map((value) => {
    peak = Math.max(peak, value);
    return value / peak - 1;
  });
}

function drawChart() {
  if (!result) return;
  const holder = $("chart");
  const { width, height } = holder.getBoundingClientRect();
  const { equity, benchmark, position, strategy_metrics: s, benchmark_metrics: b } = result;
  const last = equity.length - 1;
  const plotWidth = width - 66;
  const axis = 20;
  const lossHeight = 56;
  const stripHeight = 10;
  const plotHeight = height - axis - lossHeight - stripHeight - 24;
  const stripTop = plotHeight + 10;
  const lossTop = stripTop + stripHeight + 10;

  const values = [...equity, ...benchmark];
  const step = niceStep(Math.max(...values) - Math.min(...values));
  const low = Math.floor(Math.min(...values) / step) * step;
  const high = Math.ceil(Math.max(...values) / step) * step;
  const x = (t) => (t / last) * plotWidth;
  const y = (value) => plotHeight - ((value - low) / (high - low)) * plotHeight;
  const path = (curve, scale) =>
    curve.map((value, t) => `${t ? "L" : "M"}${x(t).toFixed(1)} ${scale(value).toFixed(1)}`).join("");

  const root = svg("svg", {
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label":
      `Growth over three years. Strategy ${percent(s.total_return, true)}, buy and hold ${percent(b.total_return, true)}. ` +
      `Worst strategy drawdown ${percent(s.max_drawdown)}.`,
  });

  const count = Math.round((high - low) / step);
  for (let i = 0; i <= count; i += 1) {
    const value = low + i * step;
    if (i < count && i % 2 === 0) {
      root.append(svg("rect", { class: "band", x: 0, y: y(value + step), width: plotWidth, height: y(value) - y(value + step) }));
    }
    const label = percent(value - 1, true).replace(".0%", "%");
    root.append(svg("text", { x: plotWidth + 8, y: clamp(y(value) + 4, 11, plotHeight) }, label));
  }
  root.append(svg("line", { class: "par", x1: 0, x2: plotWidth, y1: y(1), y2: y(1) }));

  for (let year = 0; year < 3; year += 1) {
    const start = x((year * last) / 3);
    if (year) root.append(svg("line", { class: "rule-line", x1: start, x2: start, y1: 0, y2: height - axis }));
    root.append(svg("text", { x: start, y: height - 4 }, `Year ${year + 1}`));
  }

  root.append(svg("path", { class: "hold", d: path(benchmark, y) }), svg("path", { class: "equity", d: path(equity, y) }));

  for (let from = 1; from <= last;) {
    let to = from;
    while (to < last && position[to + 1] === position[from]) to += 1;
    root.append(svg("rect", {
      class: { 1: "long", 0: "flat", "-1": "short" }[position[from]],
      x: x(from - 1),
      y: stripTop,
      width: x(to) - x(from - 1),
      height: stripHeight,
    }));
    from = to + 1;
  }

  const losses = drawdowns(equity);
  const deepest = Math.min(...losses, -0.01);
  const lossY = (value) => lossTop + (value / deepest) * (lossHeight - 4);
  root.append(
    svg("path", { class: "drawdown", d: `${path(losses, lossY)}L${x(last)} ${lossTop}L0 ${lossTop}Z` }),
    svg("text", { x: plotWidth + 8, y: stripTop + 9 }, "Position"),
    svg("text", { x: plotWidth + 8, y: lossTop + 12 }, "Drawdown"),
    svg("text", { x: plotWidth + 8, y: lossTop + lossHeight - 4 }, percent(deepest)),
  );

  const cursor = svg("line", { class: "cursor", y1: 0, y2: height - axis, visibility: "hidden" });
  const dot = svg("circle", { class: "dot", r: 5, visibility: "hidden" });
  root.append(cursor, dot);
  holder.replaceChildren(root);

  const read = (t) => {
    const stance = { 1: "long", 0: "out of the market", "-1": "short" }[position[t]];
    $("readout").replaceChildren(
      el("span", { className: "key" }, "Strategy ", el("b", { textContent: percent(equity[t] - 1, true) })),
      el("span", { className: "key hold" }, "Buy and hold ", el("b", { textContent: percent(benchmark[t] - 1, true) })),
      el("span", {}, "Drawdown ", el("b", { textContent: percent(losses[t]) })),
      el("span", { className: "when", textContent: `Day ${t}, ${stance}` }),
    );
  };
  read(last);

  root.addEventListener("pointermove", (event) => {
    const offset = event.clientX - root.getBoundingClientRect().left;
    const t = clamp(Math.round((offset / plotWidth) * last), 0, last);
    cursor.setAttribute("x1", x(t));
    cursor.setAttribute("x2", x(t));
    dot.setAttribute("cx", x(t));
    dot.setAttribute("cy", y(equity[t]));
    for (const mark of [cursor, dot]) mark.setAttribute("visibility", "visible");
    read(t);
  });
  root.addEventListener("pointerleave", () => {
    for (const mark of [cursor, dot]) mark.setAttribute("visibility", "hidden");
    read(last);
  });
}

/* ---------- Start ---------- */

let debounce;
$("controls").addEventListener("submit", (event) => event.preventDefault());
$("controls").addEventListener("input", (event) => {
  if (event.target.name === "strategy") {
    selectStrategy(event.target.value);
    return;
  }
  describeControls();
  clearTimeout(debounce);
  debounce = setTimeout(runBacktest, 120);
});
$("reroll").addEventListener("click", () => {
  seed = Math.floor(Math.random() * 1_000_000);
  runBacktest();
});
new ResizeObserver(drawChart).observe($("chart"));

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
    $("verdict").textContent = "The backtest did not load";
    $("verdict-detail").textContent = `${error.message} Reload the page to try again.`;
    return;
  }
  $("strategies").replaceChildren(...strategies.map((s, i) => el("label", {},
    el("input", { type: "radio", name: "strategy", value: s.id, checked: i === 0 }),
    el("span", { textContent: s.name }))));
  readUrl();
  await runBacktest();
}

showRelease().catch(() => { $("release").textContent = "Release unknown"; });
startBench().then(loadShelf);
