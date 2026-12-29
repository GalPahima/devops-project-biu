const $ = (id) => document.getElementById(id);

/* ---------- Helpers ---------- */

async function api(path, options) {
  const response = await fetch(path, options);
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new Error(errorText(data, response.status));
  return data;
}

function errorText(data, status) {
  if (Array.isArray(data?.detail)) return data.detail.map((e) => e.msg.replace("Value error, ", "")).join(". ");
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

const dollars = (value) => value.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
const shortDollars = (value) => value.toLocaleString("en-US", { style: "currency", currency: "USD", notation: "compact", maximumSignificantDigits: 3 });
const percent = (value, sign = false) => {
  const text = `${Math.abs(value * 100).toFixed(1)}%`;
  if (text === "0.0%") return text;
  if (value < 0) return `−${text}`;
  return sign ? `+${text}` : text;
};
const day = (iso, options) => new Date(`${iso}T00:00Z`).toLocaleDateString("en-GB", { timeZone: "UTC", ...options });
const monthYear = (iso) => day(iso, { month: "short", year: "numeric" });
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

/* ---------- Pictures ---------- */

const PICTURES = {
  sp500: ["M8 40V26M20 40V16M32 40V22M44 40V6"],
  nasdaq100: ["M14 14H38V38H14Z", "M20 14V6M32 14V6M20 46V38M32 46V38M14 20H6M14 32H6M46 20H38M46 32H38"],
  world: ["M26 6A20 20 0 1 1 26 46A20 20 0 1 1 26 6Z", "M6 26H46M26 6C14 18 14 34 26 46M26 6C38 18 38 34 26 46"],
  defense: ["M26 5L43 12V25C43 36 36 43 26 47C16 43 9 36 9 25V12Z", "M18 26L24 32L35 20"],
  financials: ["M6 19L26 6L46 19Z", "M12 24V38M21 24V38M31 24V38M40 24V38M6 44H46"],
  energy: ["M29 5L11 29H25L22 47L41 22H27Z"],
};

const picture = (id) =>
  svg("svg", { class: "picture", viewBox: "0 0 52 52", "aria-hidden": "true" },
    ...(PICTURES[id] ?? PICTURES.sp500).map((d) => svg("path", { d })));

/* ---------- Simulation ---------- */

const controls = $("controls").elements;
let assets = [];
let result = null;
let request = null;
let debounce;

const assetName = () => assets.find((a) => a.id === controls.asset.value).name;

function describe(outcome) {
  const { amount } = result.params;
  return {
    once: `${dollars(amount)} in ${assetName()} on the first day.`,
    monthly: `${dollars(result.monthly_amount)} in ${assetName()} each month, for ${result.months} months.`,
    mix: `${dollars(amount)} on the first day, split equally between S&P 500, Nasdaq-100 and World.`,
  }[outcome.id];
}

function readUrl() {
  const query = new URLSearchParams(location.search);
  const asset = [...document.querySelectorAll("[name=asset]")].find((input) => input.value === query.get("asset"));
  if (asset) asset.checked = true;
  for (const name of ["from_year", "to_year"]) {
    if ([...controls[name].options].some((option) => option.value === query.get(name))) controls[name].value = query.get(name);
  }
  if (query.has("amount")) controls.amount.value = query.get("amount");
  if (!controls.amount.checkValidity()) controls.amount.value = controls.amount.defaultValue;
}

async function run({ animate = true } = {}) {
  clearTimeout(debounce);
  request?.abort();
  if (!controls.amount.checkValidity()) {
    $("verdict").textContent = "Enter an amount from $100 to $1,000,000.";
    return;
  }
  const query = new URLSearchParams(new FormData($("controls")));
  request = new AbortController();
  $("result").setAttribute("aria-busy", "true");
  try {
    result = await api(`/simulate?${query}`, { signal: request.signal });
    history.replaceState(null, "", `?${query}`);
    renderResult();
    drawChart(animate);
  } catch (error) {
    if (error.name === "AbortError") return;
    $("verdict").textContent = `The simulation did not run. ${error.message}`;
  }
  $("result").setAttribute("aria-busy", "false");
}

function renderResult() {
  const [best, second] = [...result.outcomes].sort((a, b) => b.final_value - a.final_value);
  const lead = best.final_value - second.final_value;
  $("verdict").replaceChildren(
    el("b", { textContent: best.name }),
    ` ${best.total_return < 0 ? "lost the least" : "did best"}: ${dollars(result.params.amount)} became `,
    el("b", { textContent: dollars(best.final_value) }),
    `. That is ${lead >= 1 ? `${dollars(lead)} more than` : "level with"} “${second.name}”.`,
  );

  $("outcomes").replaceChildren(...result.outcomes.map((outcome) =>
    el("article", { className: `outcome ${outcome.id}` },
      el("h3", { className: "key", textContent: outcome.name }),
      el("p", { className: "rule", textContent: describe(outcome) }),
      el("p", { className: "final", textContent: dollars(outcome.final_value) }),
      el("dl", {},
        el("div", {},
          el("dt", { textContent: "Total return" }),
          el("dd", { className: outcome.total_return < 0 ? "down" : "", textContent: percent(outcome.total_return, true) })),
        el("div", {},
          el("dt", { textContent: "Biggest drop" }),
          el("dd", { textContent: percent(outcome.largest_drop) }),
          el("dd", { className: "when", textContent: outcome.largest_drop ? dropDates(outcome) : "" }))))));
}

function dropDates({ drop_from: from, drop_to: to }) {
  const [start, end] = [monthYear(from), monthYear(to)];
  return start === end ? start : `${start} to ${end}`;
}

/* ---------- Chart ---------- */

function niceStep(range) {
  const rough = range / 4;
  const power = 10 ** Math.floor(Math.log10(rough));
  return [1, 2, 2.5, 5, 10].map((m) => m * power).find((step) => step >= rough);
}

function timeLabels(dates) {
  const oneYear = dates[0].slice(0, 4) === dates.at(-1).slice(0, 4);
  const part = oneYear ? 7 : 4;
  return dates.flatMap((iso, t) => {
    if (t && iso.slice(0, part) === dates[t - 1].slice(0, part)) return [];
    if (oneYear && Number(iso.slice(5, 7)) % 3 !== 1) return [];
    return [[t, oneYear ? day(iso, { month: "short" }) : iso.slice(0, 4)]];
  });
}

function drawChart(animate = false) {
  if (!result) return;
  const holder = $("chart");
  const { width, height } = holder.getBoundingClientRect();
  const { dates, outcomes, params } = result;
  const last = dates.length - 1;
  const plotWidth = width - 56;
  const top = 24;
  const bottom = height - 28;

  const all = outcomes.flatMap((o) => o.values);
  const low = Math.min(...all);
  const high = Math.max(...all);
  const step = niceStep(high - low);
  const x = (t) => (t / last) * plotWidth;
  const y = (value) => bottom - ((value - low) / (high - low)) * (bottom - top);
  const path = (values) => values.map((value, t) => `${t ? "L" : "M"}${x(t).toFixed(1)} ${y(value).toFixed(1)}`).join("");

  const root = svg("svg", {
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label": `Growth of ${dollars(params.amount)}. ${outcomes.map((o) => `${o.name}: ${dollars(o.final_value)}`).join(". ")}.`,
  });

  const [once] = outcomes;
  if (once.largest_drop < 0) {
    const from = x(dates.indexOf(once.drop_from));
    const to = x(dates.indexOf(once.drop_to));
    const onLeft = from < plotWidth / 2;
    root.append(
      svg("rect", { class: "drop", x: from, y: top, width: Math.max(2, to - from), height: bottom - top }),
      svg("text", { x: onLeft ? from : to, y: 13, "text-anchor": onLeft ? "start" : "end" },
        `All at once fell ${percent(-once.largest_drop)} here`),
    );
  }

  for (let level = Math.ceil(low / step) * step; level <= high; level += step) {
    root.append(
      svg("line", { class: "grid", x1: 0, x2: plotWidth, y1: y(level), y2: y(level) }),
      svg("text", { x: plotWidth + 10, y: y(level) + 4 }, shortDollars(level)),
    );
  }
  root.append(svg("line", { class: "par", x1: 0, x2: plotWidth, y1: y(params.amount), y2: y(params.amount) }));
  for (const [t, label] of timeLabels(dates)) root.append(svg("text", { x: x(t), y: height - 4 }, label));

  for (const outcome of [...outcomes].reverse()) {
    root.append(svg("path", { class: `line ${outcome.id} ${animate ? "draw" : ""}`, d: path(outcome.values) }));
  }

  const cursor = svg("line", { class: "cursor", y1: top, y2: bottom, visibility: "hidden" });
  root.append(cursor);
  holder.replaceChildren(root);

  const read = (t) => $("readout").replaceChildren(
    el("span", { className: "when", textContent: day(dates[t], { day: "numeric", month: "short", year: "numeric" }) }),
    ...outcomes.map((o) => el("span", { className: `key ${o.id}` }, `${o.name} `, el("b", { textContent: dollars(o.values[t]) }))),
  );
  read(last);

  root.addEventListener("pointermove", (event) => {
    const offset = event.clientX - root.getBoundingClientRect().left;
    const t = clamp(Math.round((offset / plotWidth) * last), 0, last);
    cursor.setAttribute("x1", x(t));
    cursor.setAttribute("x2", x(t));
    cursor.setAttribute("visibility", "visible");
    read(t);
  });
  root.addEventListener("pointerleave", () => {
    cursor.setAttribute("visibility", "hidden");
    read(last);
  });
}

let chartWidth = 0;
new ResizeObserver(([entry]) => {
  if (entry.contentRect.width === chartWidth) return;
  chartWidth = entry.contentRect.width;
  drawChart();
}).observe($("chart"));


$("controls").addEventListener("submit", (event) => event.preventDefault());
$("controls").addEventListener("input", ({ target }) => {
  const [from, to] = [controls.from_year, controls.to_year];
  if (from.value > to.value) (target === from ? to : from).value = target.value;
  if (target !== controls.amount) {
    run();
    return;
  }
  clearTimeout(debounce);
  debounce = setTimeout(() => run({ animate: false }), 250);
});

/* ---------- Saved comparisons ---------- */

const saved = { list: [] };

async function loadSaved() {
  saved.list = await api("/comparisons");
  renderSaved();
}

function renderSaved() {
  const known = saved.list.filter((c) => assets.some((a) => a.id === c.asset));
  $("saved-note").hidden = known.length > 0;
  $("saved").replaceChildren(...known.map((comparison) => {
    const { asset, from_year: from, to_year: to, amount } = comparison;
    const name = `${assets.find((a) => a.id === asset).name}, ${from === to ? from : `${from} to ${to}`}, ${dollars(amount)}`;
    const open = el("button", { type: "button", textContent: name });
    open.onclick = () => {
      for (const field of ["asset", "from_year", "to_year", "amount"]) controls[field].value = comparison[field];
      run();
      $("controls").scrollIntoView({ block: "start" });
    };
    const remove = el("button", { type: "button", className: "remove", textContent: "×" });
    remove.setAttribute("aria-label", `Delete ${name}`);
    remove.onclick = () => change(() => api(`/comparisons/${comparison.id}`, { method: "DELETE" }));
    return el("li", {}, open, remove);
  }));
}

async function change(action) {
  try {
    await action();
    await loadSaved();
  } catch (error) {
    $("saved-note").textContent = `That did not work. ${error.message}`;
    $("saved-note").hidden = false;
  }
}

$("save").addEventListener("click", () => {
  if (!controls.amount.reportValidity()) return;
  const body = JSON.stringify({
    asset: controls.asset.value,
    from_year: Number(controls.from_year.value),
    to_year: Number(controls.to_year.value),
    amount: Number(controls.amount.value),
  });
  change(() => api("/comparisons", { method: "POST", headers: { "Content-Type": "application/json" }, body }));
});

/* ---------- Release ---------- */

// While a new version rolls out, old and new pods both answer. Three new answers in a row mean it is done.
function reloadOnNewVersion(current) {
  let newer = 0;
  setInterval(async () => {
    const info = await api("/info").catch(() => null);
    newer = info && info.commit !== current ? newer + 1 : 0;
    if (newer === 3) location.reload();
  }, 2000);
}

async function showRelease() {
  const { version, commit, environment, pod, prices_from: source } = await api("/info");
  $("environment").textContent = environment;
  $("environment").className = `badge ${environment}`;
  $("environment").hidden = false;
  reloadOnNewVersion(commit);
  $("release").replaceChildren(
    el("b", { textContent: environment }),
    ` v${version}, build `,
    el("b", { textContent: commit.slice(0, 7) }),
    `, prices from ${source}, served by ${pod}`,
  );
  $("release").title = commit;
}

async function start() {
  try {
    assets = await api("/assets");
  } catch (error) {
    $("verdict").textContent = `The markets did not load. ${error.message} Reload the page to try again.`;
    return;
  }
  $("assets").append(...assets.map((asset, i) => el("label", { className: "asset", title: `Prices of the ${asset.fund} fund` },
    el("input", { type: "radio", name: "asset", value: asset.id, checked: i === 0 }),
    el("div", { className: "asset-card" },
      picture(asset.id),
      el("p", { className: "name", textContent: asset.name }),
      el("p", { className: "rule", textContent: asset.description })))));
  $("funds").textContent = assets.map((asset) => asset.fund).join(", ");
  readUrl();
  await Promise.all([run(), change(() => {})]);
}

/* ---------- Start ---------- */

showRelease().catch(() => { $("release").textContent = "Release unknown"; });
start();
