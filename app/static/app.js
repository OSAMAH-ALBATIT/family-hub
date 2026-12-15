// Family Hub web page. It only calls the existing API endpoints:
// GET /health, GET /summary, PUT /budget and POST /expenses.

const CATEGORIES = ["food", "bills", "transport", "education", "health", "other"];
const COLORS = {
  food: "#0A3540", bills: "#116071", transport: "#168D9D",
  education: "#65C6CE", health: "#A9E3E4", other: "#7E9DA6",
};
const SVG_NS = "http://www.w3.org/2000/svg";

const $ = (id) => document.getElementById(id);
const state = { month: thisMonth(), summary: null, current: null, history: [], category: "food" };

// ---------- helpers ----------
function thisMonth() {
  return new Date().toISOString().slice(0, 7); // the API uses UTC months
}

function addMonths(month, n) {
  const [y, m] = month.split("-").map(Number);
  const d = new Date(Date.UTC(y, m - 1 + n, 1));
  return d.toISOString().slice(0, 7);
}

function monthName(month, style = "long") {
  const [y, m] = month.split("-").map(Number);
  const opts = { month: style, timeZone: "UTC" };
  if (style === "long") opts.year = "numeric";
  return new Date(Date.UTC(y, m - 1, 1)).toLocaleString("en-US", opts);
}

function money(value) {
  return Number(value || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  Object.entries(props).forEach(([k, v]) => {
    if (k === "text") node.textContent = v;
    else if (k === "style") node.setAttribute("style", v);
    else node.setAttribute(k, v);
  });
  children.forEach((c) => node.appendChild(c));
  return node;
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    let detail = data.detail || `Request failed with status ${response.status}`;
    if (Array.isArray(detail)) detail = detail.map((d) => d.msg).join(". ");
    throw new Error(detail);
  }
  return data;
}

let toastTimer;
function toast(message, isError = false) {
  const t = $("toast");
  t.textContent = message;
  t.className = isError ? "toast error" : "toast";
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, 3500);
}

// ---------- health and owner ----------
async function loadHealth() {
  const pill = $("status-pill");
  const dot = $("side-dot");
  try {
    const health = await api("/health");
    pill.className = "status-pill ok";
    $("status-text").textContent = "healthy";
    dot.className = "dot ok";
    showOwner(health.owner || "");
  } catch (e) {
    pill.className = "status-pill down";
    $("status-text").textContent = "unavailable";
    dot.className = "dot down";
  }
}

function showOwner(owner) {
  const [rawName, studentId] = owner.split(" - ");
  const name = (rawName || "").toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase()).trim();
  if (!name) return;
  $("owner-name").textContent = name;
  $("owner-id").textContent = studentId ? `Student ID ${studentId}` : "";
  $("owner-initials").textContent = name.split(" ").map((w) => w[0]).join("").slice(0, 2);
  $("greeting").textContent = `Welcome back, ${name.split(" ")[0]}`;
  $("footer").textContent = `Family Hub \u00B7 ESOF401 Final Assignment \u00B7 ${name}${studentId ? " \u00B7 " + studentId : ""}`;
}

// ---------- data ----------
async function loadData() {
  const months = [5, 4, 3, 2, 1, 0].map((n) => addMonths(state.month, -n));
  try {
    state.history = await Promise.all(months.map((m) => api(`/summary?month=${m}`)));
    state.summary = state.history[state.history.length - 1];
    state.current = state.month === thisMonth() ? state.summary : await api(`/summary?month=${thisMonth()}`);
    render();
  } catch (e) {
    toast(`Could not load the summary: ${e.message}`, true);
  }
}

async function refresh() {
  await Promise.all([loadHealth(), loadData()]);
}

// ---------- rendering ----------
function render() {
  const s = state.summary;
  const name = monthName(state.month);
  const short = monthName(state.month, "long").split(" ")[0];
  $("month-label").textContent = name;
  $("hero-month").textContent = name;
  $("page-sub").textContent = `Summary of ${name}`;
  $("spent-label").textContent = `Spent in ${short}`;
  $("next-month").disabled = state.month >= thisMonth();

  renderHero(s, name);
  renderBanner(s, name);
  renderHistory();
  renderMembers(s, short, name);
  renderCategories(s, short);
  fillMemberOptions();
}

function renderHero(s, name) {
  const bar = $("progress-bar");
  $("spent").textContent = money(s.spent);
  if (s.budget === null) {
    $("remaining").textContent = "-";
    $("remaining").className = "hero-value";
    $("budget").textContent = "Not set";
    $("hero-note").textContent = `No budget is set for ${name} yet.`;
    $("pct").textContent = "0%";
    $("remaining-short").textContent = "-";
    bar.style.width = "0";
    bar.className = "progress-bar";
    return;
  }
  const pct = s.budget ? (s.spent / s.budget) * 100 : 0;
  $("remaining").textContent = money(s.remaining);
  $("remaining").className = s.remaining < 0 ? "hero-value negative" : "hero-value";
  $("budget").textContent = money(s.budget);
  $("hero-note").textContent = "Monthly budget minus everything spent this month";
  $("pct").textContent = `${Math.round(pct)}%`;
  $("remaining-short").textContent = money(s.remaining);
  bar.style.width = `${Math.min(pct, 100)}%`;
  bar.className = pct >= 100 ? "progress-bar full" : pct >= 80 ? "progress-bar warn" : "progress-bar";
}

function renderBanner(s, name) {
  const banner = $("banner");
  const button = banner.querySelector("button");
  banner.hidden = false;
  if (s.budget === null) {
    banner.className = "banner info";
    $("banner-title").textContent = `No budget set for ${name}`;
    $("banner-sub").textContent = "Set a budget first. Expenses are rejected while a month has no budget.";
    button.textContent = "Set budget";
    return;
  }
  const pct = s.budget ? (s.spent / s.budget) * 100 : 0;
  button.textContent = "Review budget";
  if (pct >= 100) {
    banner.className = "banner danger";
    $("banner-title").textContent = `The ${name} budget is fully used`;
    $("banner-sub").textContent = "New expenses will be rejected until the budget is raised.";
  } else if (pct >= 80) {
    banner.className = "banner";
    $("banner-title").textContent = `${Math.round(pct)}% of the ${name} budget is used`;
    $("banner-sub").textContent = `Expenses above ${money(s.remaining)} will be rejected until the budget is raised.`;
  } else {
    banner.hidden = true;
  }
}

function renderHistory() {
  const bars = $("bars");
  bars.replaceChildren();
  const values = state.history.map((h) => h.spent || 0);
  const max = Math.max(...values, 1);
  state.history.forEach((h, i) => {
    const current = i === state.history.length - 1;
    const fill = el("div", { class: "bar-fill", style: `height:${Math.max((values[i] / max) * 100, 3)}%`, title: `${monthName(h.month)}: ${money(values[i])}` });
    bars.appendChild(el("div", { class: current ? "bar current" : "bar" }, [fill, el("span", { text: monthName(h.month, "short") })]));
  });
  const now = values[values.length - 1];
  const before = values[values.length - 2];
  $("history-total").textContent = money(now);
  const delta = $("history-delta");
  if (before > 0) {
    const change = Math.round(((now - before) / before) * 100);
    delta.textContent = `${change >= 0 ? "+" : ""}${change}% vs ${monthName(addMonths(state.month, -1), "short")}`;
    delta.className = change > 0 ? "delta" : "delta down";
    delta.hidden = false;
  } else {
    delta.hidden = true;
  }
}

function renderMembers(s, short, name) {
  const list = $("member-list");
  list.replaceChildren();
  $("members-sub").textContent = `Who spent what in ${short}`;
  const entries = Object.entries(s.by_member || {}).sort((a, b) => b[1] - a[1]);
  if (!entries.length) {
    list.appendChild(el("div", { class: "empty", text: `No expenses recorded for ${name} yet.` }));
    return;
  }
  const total = entries.reduce((sum, [, v]) => sum + v, 0) || 1;
  entries.forEach(([member, amount]) => {
    const share = Math.round((amount / total) * 100);
    const text = el("span", { class: "member-text" }, [
      el("span", { class: "member-name", text: member }),
      el("span", { class: "member-sub", text: `${share}% of spending` }),
      el("div", { class: "member-bar" }, [el("div", { style: `width:${share}%` })]),
    ]);
    list.appendChild(el("div", { class: "member" }, [
      el("span", { class: "avatar", text: member.charAt(0) }),
      text,
      el("b", { class: "amount-out", text: `- ${money(amount)}` }),
    ]));
  });
}

function renderCategories(s, short) {
  const donut = $("donut");
  const legend = $("legend");
  donut.replaceChildren();
  legend.replaceChildren();
  $("categories-sub").textContent = `Share of ${short} spending`;
  const circle = (color, dash, offset) => {
    const c = document.createElementNS(SVG_NS, "circle");
    Object.entries({ cx: 21, cy: 21, r: 15.9155, fill: "none", stroke: color, "stroke-width": 6, "stroke-dasharray": dash, "stroke-dashoffset": offset })
      .forEach(([k, v]) => c.setAttribute(k, v));
    return c;
  };
  donut.appendChild(circle("#EEF8F7", "100 0", 0));
  const data = CATEGORIES.map((c) => [c, (s.by_category || {})[c] || 0]).filter(([, v]) => v > 0);
  const total = data.reduce((sum, [, v]) => sum + v, 0);
  if (!total) {
    legend.appendChild(el("div", { class: "member-sub", text: "No spending yet." }));
    return;
  }
  let used = 0;
  data.forEach(([category, value]) => {
    const p = (value / total) * 100;
    donut.appendChild(circle(COLORS[category], `${p} ${100 - p}`, -used));
    used += p;
    legend.appendChild(el("div", { class: "legend-row" }, [
      el("i", { style: `background:${COLORS[category]}` }),
      el("span", { text: category }),
      el("b", { text: money(value) }),
    ]));
  });
  donut.setAttribute("aria-label", "Spending by category: " + data.map(([c, v]) => `${c} ${Math.round((v / total) * 100)}%`).join(", "));
}

function fillMemberOptions() {
  const names = new Set();
  state.history.forEach((h) => Object.keys(h.by_member || {}).forEach((m) => names.add(m)));
  $("member-options").replaceChildren(...[...names].sort().map((n) => el("option", { value: n })));
}

// ---------- add expense ----------
function buildChips() {
  const chips = $("category-chips");
  CATEGORIES.forEach((c) => {
    const b = el("button", { type: "button", "aria-pressed": String(c === state.category), text: c });
    b.addEventListener("click", () => {
      state.category = c;
      chips.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    });
    chips.appendChild(b);
  });
}

function updateExpensePreview() {
  const c = state.current;
  const preview = $("expense-preview");
  const amount = parseFloat($("amount").value);
  if (!c || c.budget === null || !(amount > 0)) { preview.hidden = true; return; }
  const before = Math.round((c.spent / c.budget) * 100);
  const after = Math.round(((c.spent + amount) / c.budget) * 100);
  preview.hidden = false;
  preview.className = after >= 80 ? "preview warn" : "preview";
  preview.textContent = c.spent + amount > c.budget
    ? `This is more than the remaining ${money(c.remaining)}, so the API will reject it.`
    : `After saving, ${before}% \u2192 ${after}% of the budget will be used.`;
}

function openExpense() {
  const c = state.current;
  const month = thisMonth();
  $("expense-form").reset();
  $("expense-error").hidden = true;
  $("expense-month").textContent = `Recorded for ${monthName(month)}`;
  $("amount-hint").textContent = !c || c.budget === null
    ? `No budget is set for ${monthName(month)}. Set one first.`
    : `Must be more than 0. Remaining this month: ${money(c.remaining)}`;
  updateExpensePreview();
  $("expense-dialog").showModal();
  $("member").focus();
}

async function saveExpense(event) {
  event.preventDefault();
  const error = $("expense-error");
  const member = $("member").value.trim();
  const amount = parseFloat($("amount").value);
  error.hidden = true;
  if (!member) { error.textContent = "Enter the family member's name."; error.hidden = false; return; }
  if (Number.isNaN(amount)) { error.textContent = "Enter an amount."; error.hidden = false; return; }
  const save = $("expense-save");
  save.disabled = true;
  try {
    const result = await api("/expenses", { method: "POST", body: JSON.stringify({ member, amount, category: state.category }) });
    $("expense-dialog").close();
    toast(`Saved ${money(result.amount)} for ${result.member} (${result.category}).`);
    state.month = thisMonth();
    await loadData();
  } catch (e) {
    error.textContent = e.message;
    error.hidden = false;
  } finally {
    save.disabled = false;
  }
}

// ---------- budget ----------
function openBudget() {
  const s = state.summary;
  $("budget-form").reset();
  $("budget-error").hidden = true;
  $("budget-month").textContent = `For ${monthName(state.month)}`;
  if (s && s.budget !== null) $("budget-amount").value = s.budget;
  $("budget-hint").textContent = `Spent so far in ${monthName(state.month)}: ${money(s ? s.spent : 0)}`;
  $("budget-dialog").showModal();
  $("budget-amount").focus();
}

async function saveBudget(event) {
  event.preventDefault();
  const error = $("budget-error");
  const amount = parseFloat($("budget-amount").value);
  error.hidden = true;
  if (Number.isNaN(amount)) { error.textContent = "Enter an amount."; error.hidden = false; return; }
  const save = $("budget-save");
  save.disabled = true;
  try {
    const result = await api("/budget", { method: "PUT", body: JSON.stringify({ amount, month: state.month }) });
    $("budget-dialog").close();
    toast(`Budget for ${monthName(result.month)} set to ${money(result.amount)}.`);
    await loadData();
  } catch (e) {
    error.textContent = e.message;
    error.hidden = false;
  } finally {
    save.disabled = false;
  }
}

// ---------- events ----------
function init() {
  $("today").textContent = new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  buildChips();

  document.querySelectorAll("[data-open]").forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.open === "expense-dialog") openExpense(); else openBudget();
  }));
  document.querySelectorAll("dialog").forEach((d) => {
    d.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => d.close()));
    d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
  });
  $("amount").addEventListener("input", updateExpensePreview);
  $("expense-form").addEventListener("submit", saveExpense);
  $("budget-form").addEventListener("submit", saveBudget);
  $("refresh").addEventListener("click", refresh);
  $("prev-month").addEventListener("click", () => { state.month = addMonths(state.month, -1); loadData(); });
  $("next-month").addEventListener("click", () => {
    if (state.month < thisMonth()) { state.month = addMonths(state.month, 1); loadData(); }
  });

  refresh();
}

init();
