{
"use strict";
const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");
const sleep = (ms) => new Promise((r) => setTimeout(r, reduceMotion.matches ? 0 : ms));
const PDFJS = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/";
// Where the static files live. A host that cannot serve .py, .tex or .gz files
// overrides this with <meta name="bomberino-files" content='{"pack": url, "textSuffix": ".txt"}'>.
const FILES = { pack: "tex/texmf.pack.gz", textSuffix: "" };
try { Object.assign(FILES, JSON.parse($('meta[name="bomberino-files"]')?.content || "{}")); } catch { /* keep defaults */ }

// ------------------------------------------------------------------ algorithms
const ICONS = {
  primal: '<path d="M4 28V14l10-9 14 4v19z"/><path d="M4 28l10-9 14-10" stroke-dasharray="3 3"/><path d="M24 7h4v4"/>',
  dual: '<path d="M28 28V14L18 5 4 9v19z"/><path d="M4 4l6 6M4 4h6M4 4v6"/><circle cx="20" cy="20" r="2.5"/>',
  cutting: '<path d="M4 28V12l12-8 12 8v16z"/><path d="M2 18L30 6" stroke-dasharray="4 2"/><path d="M22 22h2M10 22h2M16 16h2"/>',
  bb: '<circle cx="16" cy="6" r="3.5"/><circle cx="7" cy="25" r="3.5"/><circle cx="25" cy="25" r="3.5"/><path d="M14 9l-5 12M18 9l5 12"/>',
};
const ALGOS = {
  primal_simplex: {
    name: "Primal simplex", icon: ICONS.primal, iter: "Pivots", integer: false,
    title: "Primal Simplex Algorithm",
    example: { nVars: 2, nConstraints: 2, c: [3, 2], A: [[1, 1], [2, 1]], b: [4, 6] },
  },
  dual_simplex: {
    name: "Dual simplex", icon: ICONS.dual, iter: "Pivots", integer: false,
    title: "Dual Simplex Algorithm",
    example: { nVars: 2, nConstraints: 2, c: [-1, -2], A: [[-1, -1], [1, -2]], b: [-3, -1] },
  },
  cutting_planes: {
    name: "Cutting planes", icon: ICONS.cutting, iter: "Cuts", integer: true,
    title: "Cutting Planes Algorithm",
    example: { nVars: 2, nConstraints: 2, c: [3, 2], A: [[2, 2], [2, -2]], b: [9, 3] },
  },
  branch_and_bound: {
    name: "Branch & bound", icon: ICONS.bb, iter: "Nodes", nodes: true, integer: true,
    title: "Branch-and-Bound Algorithm",
    example: { nVars: 2, nConstraints: 2, c: [5, 4], A: [[1, 1], [10, 6]], b: [5, 45] },
  },
};
const LIMITS = { nVars: [2, 3], nConstraints: [1, 3] };
const OPTION_DEFAULTS = { cutSelection: "largest_rhs", varSelection: "smallest_index", nodeSelection: "fifo", childOrder: "down_first" };
const STATUS = { optimal: "Optimal", unbounded: "Unbounded", infeasible: "Infeasible", max_cuts_reached: "Cut limit", no_solution: "No solution" };

// ------------------------------------------------------------------ state
const KEY = "bomberino-v1";
const clone = (x) => JSON.parse(JSON.stringify(x));
const freshProblem = (algo) => ({ ...clone(ALGOS[algo].example), title: ALGOS[algo].title });
function defaults() {
  const problems = {};
  for (const a in ALGOS) problems[a] = freshProblem(a);
  return { algo: "primal_simplex", problems, options: { ...OPTION_DEFAULTS }, buildPdf: true };
}
function sane(s) {
  try {
    const d = defaults();
    if (!s || !ALGOS[s.algo]) return null;
    for (const a in ALGOS) {
      const p = s.problems && s.problems[a];
      const ok = p && p.nVars >= LIMITS.nVars[0] && p.nVars <= LIMITS.nVars[1] && p.nConstraints >= LIMITS.nConstraints[0] &&
        p.nConstraints <= LIMITS.nConstraints[1] && p.c.length === p.nVars && p.b.length === p.nConstraints &&
        p.A.length === p.nConstraints && p.A.every((r) => r.length === p.nVars);
      const num = (v) => (Number.isInteger(v) ? v : 0);
      if (ok) d.problems[a] = { nVars: p.nVars, nConstraints: p.nConstraints, c: p.c.map(num), A: p.A.map((r) => r.map(num)), b: p.b.map(num), title: String(p.title ?? ALGOS[a].title) };
    }
    for (const k in OPTION_DEFAULTS) if (s.options && typeof s.options[k] === "string") d.options[k] = s.options[k];
    return { ...d, algo: s.algo, buildPdf: s.buildPdf !== false };
  } catch (_) { return null; }
}
let state = defaults();
const history = [];
const cur = () => state.problems[state.algo];
let saveTimer = 0;
function save() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (_) { /* private mode */ } }, 250);
}
function pushHistory() {
  history.push({ algo: state.algo, problem: clone(cur()) });
  if (history.length > 40) history.shift();
  $("#undo").disabled = false;
}

// ------------------------------------------------------------------ deck rendering
function renderStages() {
  $("#stages").setAttribute("role", "radiogroup");
  $("#stages").setAttribute("aria-label", "Algorithm");
  $("#stages").innerHTML = Object.entries(ALGOS).map(([k, a]) =>
    `<button type="button" class="stage" role="radio" data-algo="${k}" aria-checked="${k === state.algo}">
      <svg viewBox="0 0 32 32" aria-hidden="true">${a.icon}</svg><b>${a.name}</b></button>`).join("");
}

const SUB = "₀₁₂₃₄₅₆₇₈₉";
const varHtml = (j) => `x<sub>${j}</sub>`;
function cellHtml(kind, i, j, value, label) {
  return `<input class="cell" type="number" step="1" inputmode="numeric" data-k="${kind}" data-i="${i}" data-j="${j}" value="${Number(value)}" aria-label="${label}">`;
}
function renderEq() {
  const p = cur();
  const n = p.nVars;
  const eq = $("#eq");
  // Columns: label, then "coef x_j" per variable with a "+" between terms, then "≤ b".
  eq.className = `eq n${n}`;
  eq.style.gridTemplateColumns = `auto auto auto repeat(${n - 1}, auto auto auto) auto auto`;
  const term = (j, cell) => (j ? `<span class="op">+</span>` : "") + cell + `<span class="var">${varHtml(j + 1)}</span>`;
  let h = `<span class="lab">max</span>`;
  for (let j = 0; j < n; j++) h += term(j, cellHtml("c", 0, j, p.c[j], `Objective coefficient of x${j + 1}`));
  h += `<span></span><span></span>`;
  for (let i = 0; i < p.nConstraints; i++) {
    h += `<span class="lab">${i === 0 ? "s.t." : ""}</span>`;
    for (let j = 0; j < n; j++) h += term(j, cellHtml("A", i, j, p.A[i][j], `Constraint ${i + 1}, coefficient of x${j + 1}`));
    h += `<span class="rel">&le;</span>` + cellHtml("b", i, 0, p.b[i], `Constraint ${i + 1}, right-hand side`);
  }
  const vars = Array.from({ length: n }, (_, j) => "x" + SUB[j + 1]).join(", ");
  h += `<span class="lab"></span><span class="xs">${vars} ${ALGOS[state.algo].integer ? "∈ ℤ, ≥ 0" : "≥ 0"}</span>`;
  eq.innerHTML = h;
  $("#nv").value = p.nVars;
  $("#nc").value = p.nConstraints;
  $$(".stepper button").forEach((b) => {
    const [lo, hi] = LIMITS[b.dataset.step];
    const v = p[b.dataset.step] + Number(b.dataset.d);
    b.disabled = v < lo || v > hi;
  });
  markErrors(validate().cells);
}
function renderDeck() {
  $$(".stage").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.algo === state.algo)));
  $("#opts-bb").hidden = state.algo !== "branch_and_bound";
  $("#opts-cp").hidden = state.algo !== "cutting_planes";
  for (const k in OPTION_DEFAULTS) {
    const r = $(`input[name=${k}][value=${state.options[k]}]`);
    if (r) r.checked = true;
  }
  $("#title").value = cur().title;
  $("#pdf-toggle").checked = state.buildPdf;
  $("#m-iter-label").textContent = ALGOS[state.algo].iter;
  renderEq();
}

// ------------------------------------------------------------------ validation
function validate() {
  const p = cur();
  const cells = [];
  let msg = "";
  const check = (k, i, j, v, extra) => {
    if (!Number.isInteger(v)) { cells.push(`${k}${i}-${j}`); msg ||= "Coefficients must be whole numbers."; }
    else if (Math.abs(v) > 999) { cells.push(`${k}${i}-${j}`); msg ||= "Keep coefficients between -999 and 999."; }
    else if (extra) { cells.push(`${k}${i}-${j}`); msg ||= extra; }
  };
  const dual = state.algo === "dual_simplex";
  p.c.forEach((v, j) => check("c", 0, j, v, dual && v > 0 ? "Dual simplex starts dual feasible: objective coefficients must be ≤ 0." : ""));
  p.A.forEach((row, i) => row.forEach((v, j) => check("A", i, j, v)));
  p.b.forEach((v, i) => check("b", i, 0, v, !dual && v < 0 ? "Right-hand sides must be ≥ 0." : ""));
  return { ok: !msg, msg, cells };
}
function markErrors(cells) {
  const bad = new Set(cells);
  $$(".cell").forEach((el) => el.classList.toggle("bad", bad.has(`${el.dataset.k}${el.dataset.i}-${el.dataset.j}`)));
}
function showFormError(msg) {
  $("#form-err").textContent = msg || "";
  $("#form-err").hidden = !msg;
}

// ------------------------------------------------------------------ deck events
function bindDeck() {
  $("#stages").addEventListener("click", (e) => {
    const b = e.target.closest(".stage");
    if (!b || b.dataset.algo === state.algo) return;
    state.algo = b.dataset.algo;
    sfx("tick");
    showFormError("");
    renderDeck();
    save();
  });
  $("#stages").addEventListener("keydown", (e) => {
    if (!["ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"].includes(e.key)) return;
    const keys = Object.keys(ALGOS);
    const d = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : -1;
    state.algo = keys[(keys.indexOf(state.algo) + d + keys.length) % keys.length];
    renderDeck();
    $(`.stage[data-algo=${state.algo}]`).focus();
    save();
    e.preventDefault();
  });
  $$(".stepper button").forEach((b) => b.addEventListener("click", () => {
    const p = cur();
    const key = b.dataset.step;
    const v = p[key] + Number(b.dataset.d);
    const [lo, hi] = LIMITS[key];
    if (v < lo || v > hi) return;
    pushHistory();
    const dual = state.algo === "dual_simplex";
    if (key === "nVars") {
      p.nVars = v;
      p.c = resize(p.c, v, dual ? -1 : 1);
      p.A = p.A.map((r) => resize(r, v, dual ? -1 : 1));
    } else {
      p.nConstraints = v;
      p.A = resize(p.A, v, null).map((r) => r || Array(p.nVars).fill(dual ? -1 : 1));
      p.b = resize(p.b, v, dual ? -2 : 4);
    }
    sfx("tick");
    renderEq();
    save();
  }));
  $("#eq").addEventListener("input", (e) => {
    const el = e.target.closest(".cell");
    if (!el) return;
    const p = cur();
    const raw = el.value.trim();
    const v = raw === "" ? NaN : Number(raw);
    const { k, i, j } = el.dataset;
    if (k === "c") p.c[j] = v; else if (k === "A") p.A[i][j] = v; else p.b[i] = v;
    const res = validate();
    markErrors(res.cells);
    if (res.ok) showFormError("");
    save();
  });
  $("#title").addEventListener("input", (e) => { cur().title = e.target.value; save(); });
  $$(".opts input").forEach((r) => r.addEventListener("change", () => { state.options[r.name] = r.value; sfx("tick"); save(); }));
  $("#pdf-toggle").addEventListener("change", (e) => { state.buildPdf = e.target.checked; save(); });
  $("#undo").addEventListener("click", () => {
    const last = history.pop();
    if (!last) return;
    state.algo = last.algo;
    state.problems[last.algo] = last.problem;
    $("#undo").disabled = !history.length;
    showFormError("");
    renderDeck();
    save();
  });
  $("#reset").addEventListener("click", () => {
    pushHistory();
    state.problems[state.algo] = freshProblem(state.algo);
    showFormError("");
    renderDeck();
    save();
  });
  $("#lucky").addEventListener("click", lucky);
  $("#solve").addEventListener("click", () => run());
  document.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); run(); }
  });
}
function resize(arr, n, fill) {
  const out = arr.slice(0, n);
  while (out.length < n) out.push(fill === null ? null : fill);
  return out;
}

// ------------------------------------------------------------------ python worker
const PY = { seq: 0, wait: new Map(), stage: "starting", stageAt: performance.now() };
PY.worker = new Worker("py-worker.js#" + encodeURIComponent(FILES.textSuffix));
PY.ready = new Promise((res, rej) => { PY.ok = res; PY.fail = rej; });
PY.worker.onmessage = ({ data }) => {
  if (data.type === "stage") { PY.stage = data.stage; PY.stageAt = performance.now(); }
  else if (data.type === "ready") { PY.stage = "ready"; PY.ok(); }
  else if (data.type === "fatal") PY.fail(new Error(data.error));
  else {
    const w = PY.wait.get(data.id);
    if (!w) return;
    PY.wait.delete(data.id);
    if (data.error) w.rej(new Error(data.error)); else w.res(data.result);
  }
};
PY.worker.onerror = (e) => PY.fail(new Error(e.message || "The Python worker failed to start."));
const py = (op, extra) => new Promise((res, rej) => {
  const id = ++PY.seq;
  PY.wait.set(id, { res, rej });
  PY.worker.postMessage({ id, op, ...extra });
});

// ------------------------------------------------------------------ TeX engine
const TEX = { got: 0, total: 6.6e6, worker: null, ready: null };
function bootTex() {
  TEX.ready = (async () => {
    const [decla, logo] = await Promise.all([
      fetch("tex/decla.tex" + FILES.textSuffix, { cache: "no-cache" }).then((r) => r.text()),
      fetch("tex/logo.png", { cache: "no-cache" }).then((r) => r.arrayBuffer()),
    ]);
    TEX.decla = decla;
    TEX.logo = new Uint8Array(logo);
    const [pack, worker] = await Promise.all([fetchPack(), startEngine()]);
    await new Promise((res, rej) => {
      worker.onmessage = ({ data }) => { if (data.cmd === "preload") res(); };
      worker.onerror = () => rej(new Error("The TeX engine crashed while loading its files."));
      worker.postMessage({ cmd: "preload", pack }, [pack]);
    });
    TEX.worker = worker;
  })();
  return TEX.ready;
}
function startEngine() {
  return new Promise((res, rej) => {
    const w = new Worker("engine/swiftlatexpdftex.js");
    w.onmessage = ({ data }) => (data.result === "ok" ? res(w) : rej(new Error("The TeX engine failed to start.")));
    w.onerror = () => rej(new Error("The TeX engine failed to start."));
  });
}
async function fetchPack() {
  const r = await fetch(FILES.pack, { cache: "no-cache" });
  if (!r.ok) throw new Error(`TeX pack: HTTP ${r.status}`);
  TEX.total = Number(r.headers.get("Content-Length")) || TEX.total;
  const reader = r.body.getReader();
  const chunks = [];
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value);
    TEX.got += value.length;
  }
  let bytes = new Uint8Array(TEX.got);
  let o = 0;
  for (const c of chunks) { bytes.set(c, o); o += c.length; }
  bytes = await unwrapZip(bytes);
  if (bytes[0] === 0x1f && bytes[1] === 0x8b) bytes = await inflate(bytes, "gzip"); // no Content-Encoding from the server
  return bytes.byteLength === bytes.buffer.byteLength ? bytes.buffer : bytes.slice().buffer;
}
async function inflate(bytes, format) {
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream(format));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}
// Hosts that only store .zip files get the pack as a one-entry zip: unwrap it.
async function unwrapZip(bytes) {
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (bytes.length < 30 || v.getUint32(0, true) !== 0x04034b50) return bytes;
  const method = v.getUint16(8, true);
  const size = v.getUint32(18, true);
  const start = 30 + v.getUint16(26, true) + v.getUint16(28, true);
  const data = bytes.subarray(start, start + size);
  if (method === 0) return data;
  if (method === 8) return inflate(data, "deflate-raw");
  throw new Error(`TeX pack: unsupported zip method ${method}`);
}
function texCompile(source) {
  return new Promise((resolve) => {
    const w = TEX.worker;
    w.onmessage = ({ data }) => { if (data.cmd === "compile") resolve(data); };
    w.onerror = () => resolve({ result: "failed", status: -254, log: "The TeX engine crashed." });
    w.postMessage({ cmd: "flushcache" });
    w.postMessage({ cmd: "writefile", url: "decla.tex", src: TEX.decla });
    w.postMessage({ cmd: "writefile", url: "logo.png", src: TEX.logo });
    w.postMessage({ cmd: "writefile", url: "main.tex", src: source });
    w.postMessage({ cmd: "setmainfile", url: "main.tex" });
    w.postMessage({ cmd: "compilelatex" });
  });
}

// ------------------------------------------------------------------ the bomb
const fuse = { shown: 0, goal: 0, creep: null, raf: 0 };
const fusePath = $("#fuse-mask");
const FUSE_LEN = fusePath.getTotalLength();
function fuseDraw() {
  const vis = FUSE_LEN * (1 - fuse.shown);
  fusePath.style.strokeDasharray = `${vis} ${FUSE_LEN + 20}`;
  const pt = fusePath.getPointAtLength(vis);
  $("#spark").setAttribute("transform", `translate(${pt.x} ${pt.y})`);
  $("#meter").style.width = `${(fuse.shown * 100).toFixed(1)}%`;
}
function fuseFrame() {
  fuse.raf = 0;
  if (fuse.creep) {
    const c = fuse.creep;
    fuse.goal = Math.max(fuse.goal, c.from + (c.to - c.from) * (1 - Math.exp(-(performance.now() - c.t0) / c.tau)));
  }
  fuse.shown = reduceMotion.matches ? fuse.goal : fuse.shown + (fuse.goal - fuse.shown) * 0.12;
  if (Math.abs(fuse.goal - fuse.shown) < 0.0005) fuse.shown = fuse.goal;
  fuseDraw();
  if (fuse.creep || fuse.shown !== fuse.goal) fuse.raf = requestAnimationFrame(fuseFrame);
}
function fuseTo(goal) { fuse.creep = null; fuse.goal = Math.max(fuse.goal, goal); if (!fuse.raf) fuse.raf = requestAnimationFrame(fuseFrame); }
function fuseCreep(to, tau) { fuse.creep = { from: fuse.goal, to, t0: performance.now(), tau }; if (!fuse.raf) fuse.raf = requestAnimationFrame(fuseFrame); }
function fuseReset() { fuse.shown = fuse.goal = 0; fuse.creep = null; fuseDraw(); }

const overlay = $("#overlay");
function overlayShow(title, sub, cls = "busy") {
  overlay.hidden = false;
  overlay.className = `stage-overlay ${cls}`;
  $("#ov-title").textContent = title;
  $("#ov-sub").textContent = sub;
}
function overlaySub(sub) { $("#ov-sub").textContent = sub; }
async function boom(word) {
  fuseTo(1);
  await sleep(380);
  const burst = $("#burst");
  const colors = ["#ffd23f", "#ff4f1f", "#ffffff", "#ff9b3d", "#2f6fe0"];
  burst.innerHTML = Array.from({ length: 22 }, (_, i) => {
    const a = (i / 22) * Math.PI * 2 + Math.random() * 0.3;
    const d = 90 + Math.random() * 110;
    return `<i style="--dx:${(Math.cos(a) * d).toFixed(0)}px;--dy:${(Math.sin(a) * d).toFixed(0)}px;--r:${(Math.random() * 360).toFixed(0)}deg;--c:${colors[i % colors.length]}"></i>`;
  }).join("");
  $(".boom-word").textContent = word || "BOOM!";
  overlay.classList.add("boom");
  sfx("boom");
  await sleep(1100);
  overlay.hidden = true;
  overlay.className = "stage-overlay";
}

// ------------------------------------------------------------------ results
let last = null; // { algo, tex, pdf: Uint8Array|null, log }
function fracApprox(s) {
  const m = /^(-?\d+)\/(\d+)$/.exec(s || "");
  return m ? `≈ ${(Number(m[1]) / Number(m[2])).toFixed(4).replace(/0+$/, "")}` : "";
}
function renderHud(res, algo, nVars) {
  const value = res.optimalValue;
  $("#m-value").textContent = value ?? "–";
  $("#m-approx").textContent = fracApprox(value);
  $("#m-status").textContent = STATUS[res.status] || res.status;
  $("#m-status").classList.toggle("warn", res.status !== "optimal");
  $("#m-iter-label").textContent = ALGOS[algo].iter;
  // B&B reports subproblems; the panel counts tree nodes (root included), as numbered in the PDF.
  $("#m-iter").textContent = ALGOS[algo].nodes ? res.iterations + 1 : res.iterations;
  const sol = $("#m-sol");
  sol.replaceChildren();
  // Only the decision variables x_1..x_n: slacks and cut variables stay in the PDF.
  const entries = Object.entries(res.solution || {})
    .map(([k, v]) => [Number(k.split("_")[1]), v])
    .filter(([i]) => i <= nVars)
    .sort((a, b) => a[0] - b[0]);
  if (!entries.length) { sol.textContent = res.status === "optimal" ? "" : "No optimal solution to report."; return; }
  sol.append("x* :  ");
  entries.forEach(([i, v], idx) => {
    const b = document.createElement("b");
    b.textContent = `x${String(i).split("").map((d) => SUB[d]).join("")} = ${v}`;
    sol.append(idx ? "  ·  " : "", b);
  });
}
function selectTab(name) {
  for (const t of ["pdf", "tex", "log"]) {
    $(`#tab-${t}`).setAttribute("aria-selected", String(t === name));
    $(`#view-${t}`).hidden = t !== name;
  }
}
let pdfDoc = null;
let pdfObserver = null;
let renderToken = 0;
let pdfUrl = "";
function ensurePdfWorker() {
  const opts = window.pdfjsLib.GlobalWorkerOptions;
  if (opts.workerPort || opts.workerSrc) return;
  try {
    const blob = new Blob([`importScripts("${PDFJS}pdf.worker.min.js");`], { type: "text/javascript" });
    opts.workerPort = new Worker(URL.createObjectURL(blob));
  } catch (_) {
    opts.workerSrc = PDFJS + "pdf.worker.min.js";
  }
}
function emptyPages(msg) {
  const host = $("#pages");
  host.innerHTML = "";
  const p = document.createElement("p");
  p.className = "empty";
  p.textContent = msg;
  host.append(p);
}
async function showPdf(bytes) {
  const token = ++renderToken;
  const host = $("#pages");
  if (pdfUrl) URL.revokeObjectURL(pdfUrl);
  pdfUrl = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
  const open = $("#open-pdf");
  open.hidden = !!window.claude; // the artifact frame cannot open blob tabs
  open.href = pdfUrl;
  if (!window.pdfjsLib) { // PDF.js unavailable: let the browser viewer do it
    host.innerHTML = "";
    const f = document.createElement("iframe");
    f.title = "PDF preview";
    f.src = pdfUrl;
    host.append(f);
    return;
  }
  ensurePdfWorker();
  const doc = await window.pdfjsLib.getDocument({ data: bytes.slice() }).promise;
  if (token !== renderToken) { doc.destroy(); return; }
  if (pdfDoc) pdfDoc.destroy();
  pdfDoc = doc;
  $("#m-pages").textContent = doc.numPages;
  const vp = (await doc.getPage(1)).getViewport({ scale: 1 });
  if (pdfObserver) pdfObserver.disconnect();
  pdfObserver = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      pdfObserver.unobserve(e.target);
      drawPage(doc, e.target, token);
    }
  }, { root: $("#view-pdf"), rootMargin: "800px 0px" });
  host.innerHTML = "";
  for (let i = 1; i <= doc.numPages; i++) {
    const d = document.createElement("div");
    d.className = "page";
    d.dataset.n = i;
    d.style.aspectRatio = `${vp.width} / ${vp.height}`;
    host.append(d);
    pdfObserver.observe(d);
  }
  $("#view-pdf").scrollTop = 0;
}
async function drawPage(doc, el, token) {
  try {
    const page = await doc.getPage(Number(el.dataset.n));
    const base = page.getViewport({ scale: 1 });
    const viewport = page.getViewport({ scale: (el.clientWidth * Math.min(devicePixelRatio || 1, 2)) / base.width });
    const canvas = document.createElement("canvas");
    canvas.width = Math.floor(viewport.width);
    canvas.height = Math.floor(viewport.height);
    await page.render({ canvasContext: canvas.getContext("2d"), viewport }).promise;
    if (token === renderToken) el.replaceChildren(canvas);
  } catch (_) { /* document replaced while rendering */ }
}
function firstTexError(log) {
  const lines = (log || "").split("\n");
  const i = lines.findIndex((l) => l.startsWith("!"));
  return i < 0 ? "" : lines.slice(i, i + 2).join(" ").replace(/\s+/g, " ").trim();
}

// ------------------------------------------------------------------ actions
let busy = false;
function setBusy(on) {
  busy = on;
  $("#solve").disabled = on;
  $("#lucky").disabled = on;
}
async function lucky() {
  if (busy) return;
  const p = cur();
  try {
    await PY.ready;
    const res = await py("lucky", { payload: { algo: state.algo, nVars: p.nVars, nConstraints: p.nConstraints } });
    if (res.error) throw new Error(res.error);
    pushHistory();
    Object.assign(p, { c: res.c, A: res.A, b: res.b });
    sfx("coin");
    showFormError("");
    renderEq();
    save();
    $("#solve").classList.add("pressed");
    setTimeout(() => $("#solve").classList.remove("pressed"), 160);
  } catch (e) {
    showFormError(e.message);
    sfx("err");
  }
}
async function run({ auto = false, carry = false } = {}) {
  if (busy) return;
  const check = validate();
  markErrors(check.cells);
  if (!check.ok) { showFormError(check.msg); sfx("err"); return; }
  showFormError("");
  const algo = state.algo;
  const p = cur();
  const payload = { algo, ...p, ...state.options };
  const wantPdf = state.buildPdf && TEX.worker !== "broken";
  setBusy(true);
  if (!auto) sfx("start");
  if (!carry) fuseReset();
  const start = fuse.goal;
  overlayShow(auto ? "Demo run" : "Solving", "Pivoting exact fractions");
  if (!auto && innerWidth < 1040) $(".screen").scrollIntoView({ behavior: reduceMotion.matches ? "auto" : "smooth", block: "start" });
  fuseCreep(start + (1 - start) * 0.3, 500);
  try {
    await PY.ready;
    const res = await py("solve", { payload });
    if (res.error) throw new Error(res.error);
    renderHud(res, algo, p.nVars);
    $("#tex-src").textContent = res.tex;
    last = { algo, tex: res.tex, pdf: null, log: "" };
    $("#dl-zip").disabled = false;
    $("#dl-pdf").disabled = true;
    $("#m-pages").textContent = "–";
    if (!wantPdf) {
      $("#log-src").textContent = "PDF build was switched off for this run.";
      selectTab("tex");
      await boom("DONE!");
      return;
    }
    overlaySub("Typesetting with pdfLaTeX");
    fuseCreep(start + (1 - start) * 0.94, 400 + res.tex.length / 60);
    await TEX.ready;
    const out = await texCompile(res.tex);
    last.log = out.log || "";
    $("#log-src").textContent = last.log || "No log.";
    if (out.result !== "ok") {
      if (out.status === -254) { TEX.worker.terminate(); bootTex(); }
      throw new Error(`The PDF did not compile. ${firstTexError(out.log)} See the Log tab.`.trim());
    }
    last.pdf = new Uint8Array(out.pdf);
    $("#dl-pdf").disabled = false;
    selectTab("pdf");
    const shown = showPdf(last.pdf);
    await boom();
    await shown;
  } catch (e) {
    overlay.hidden = true;
    showFormError(e.message);
    if (last && last.log) selectTab("log");
    sfx("err");
  } finally {
    setBusy(false);
  }
}

// ------------------------------------------------------------------ downloads, copy, sound, toast
let downloads = null;
if (window.claude && window.claude.use) {
  window.claude.use("downloads").then((ns) => {
    downloads = ns;
    if (!ns) for (const id of ["#dl-pdf", "#dl-zip"]) $(id).hidden = true; // this view cannot save files
  }, () => {});
}
function toast(msg) {
  const t = document.createElement("div");
  t.className = "toast";
  t.setAttribute("role", "status");
  t.textContent = msg;
  document.body.append(t);
  setTimeout(() => t.remove(), 2600);
}
async function saveFile(name, blob) {
  if (window.claude) {
    if (!downloads) { toast("Downloads are not available in this view."); return; }
    try { await downloads.save({ filename: name, data: blob }); }
    catch (e) { if (e && e.code !== "declined") toast("The download could not be saved here."); }
    return;
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
function fileStem() {
  const t = (cur().title || last.algo).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  return t || "bomberino";
}
function bindOutput() {
  for (const t of ["pdf", "tex", "log"]) $(`#tab-${t}`).addEventListener("click", () => selectTab(t));
  $(".tabs").addEventListener("keydown", (e) => {
    const tabs = $$('[role=tab]');
    const i = tabs.indexOf(document.activeElement);
    if (i < 0 || !["ArrowLeft", "ArrowRight"].includes(e.key)) return;
    const next = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
    next.focus();
    next.click();
  });
  $("#dl-pdf").addEventListener("click", () => { if (last && last.pdf) saveFile(`${fileStem()}.pdf`, new Blob([last.pdf], { type: "application/pdf" })); });
  $("#dl-zip").addEventListener("click", async () => {
    if (!last) return;
    try {
      const bytes = await py("zip", { tex: last.tex });
      saveFile(`${fileStem()}.zip`, new Blob([bytes], { type: "application/zip" }));
    } catch (e) { toast(e.message); }
  });
  $("#copy-tex").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText($("#tex-src").textContent); toast("LaTeX copied"); }
    catch (_) {
      const r = document.createRange();
      r.selectNodeContents($("#tex-src"));
      getSelection().removeAllRanges();
      getSelection().addRange(r);
      toast("Selected: press Ctrl+C to copy");
    }
  });
}
// Sound is always on (mute the tab to silence it). Browsers only allow audio
// after the viewer's first click or key, so stay quiet until then.
let actx = null;
function sfx(kind) {
  if (navigator.userActivation && !navigator.userActivation.hasBeenActive) return;
  try {
    actx = actx || new (window.AudioContext || window.webkitAudioContext)();
    if (actx.state === "suspended") actx.resume();
    const t = actx.currentTime;
    const tone = (f, d, at = 0, vol = 0.05, type = "square") => {
      const o = actx.createOscillator();
      const g = actx.createGain();
      o.type = type;
      o.frequency.setValueAtTime(f, t + at);
      g.gain.setValueAtTime(vol, t + at);
      g.gain.exponentialRampToValueAtTime(0.0001, t + at + d);
      o.connect(g).connect(actx.destination);
      o.start(t + at);
      o.stop(t + at + d + 0.02);
    };
    if (kind === "tick") tone(880, 0.05);
    else if (kind === "coin") { tone(988, 0.08); tone(1319, 0.28, 0.08); }
    else if (kind === "start") { tone(523, 0.08); tone(659, 0.08, 0.08); tone(784, 0.16, 0.16); }
    else if (kind === "err") { tone(196, 0.14); tone(147, 0.3, 0.14); }
    else if (kind === "boom") {
      const len = Math.floor(actx.sampleRate * 0.7);
      const buf = actx.createBuffer(1, len, actx.sampleRate);
      const ch = buf.getChannelData(0);
      for (let i = 0; i < len; i++) ch[i] = (Math.random() * 2 - 1) * (1 - i / len) ** 2;
      const src = actx.createBufferSource();
      const lp = actx.createBiquadFilter();
      const g = actx.createGain();
      src.buffer = buf;
      lp.type = "lowpass";
      lp.frequency.setValueAtTime(1800, t);
      lp.frequency.exponentialRampToValueAtTime(60, t + 0.7);
      g.gain.value = 0.5;
      src.connect(lp).connect(g).connect(actx.destination);
      src.start(t);
    }
  } catch (_) { /* audio unavailable */ }
}

// ------------------------------------------------------------------ boot
async function boot() {
  overlayShow("Loading", "Waking up Bomberino", "busy");
  fuseReset();
  // The first fuse covers boot (60%) and the demo run that follows (40%).
  const PY_LABEL = { starting: "starting", runtime: "downloading runtime", modules: "loading solvers", ready: "ready" };
  const ticker = setInterval(() => {
    const t = performance.now() - PY.stageAt;
    const pyFrac = { starting: 0.02, runtime: 0.05 + 0.6 * (1 - Math.exp(-t / 3500)), modules: 0.85, ready: 1 }[PY.stage] ?? 0;
    const texFrac = TEX.worker && TEX.worker !== "broken" ? 1 : Math.min(TEX.got / TEX.total, 1) * 0.92;
    fuseTo(0.6 * (0.45 * pyFrac + 0.55 * texFrac));
    overlaySub(`Python ${PY_LABEL[PY.stage] || PY.stage} · TeX ${(TEX.got / 1e6).toFixed(1)} of ${(TEX.total / 1e6).toFixed(1)} MB`);
  }, 120);

  const pyDone = PY.ready;
  const texDone = bootTex().catch((e) => {
    TEX.worker = "broken";
    $("#pdf-toggle").checked = false;
    $("#pdf-toggle").disabled = true;
    toast(`PDF engine unavailable: ${e.message} LaTeX output still works.`);
  });
  try {
    await pyDone;
  } catch (e) {
    clearInterval(ticker);
    overlayShow("Out of order", `The Python engine did not load: ${e.message}`, "ov-err");
    return;
  }
  await texDone;
  clearInterval(ticker);
  fuseTo(0.6);
  await run({ auto: true, carry: true });
}

function start(data) {
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem(KEY)); } catch (_) { /* no storage */ }
  state = sane(data) || sane(saved) || defaults();
  renderStages();
  renderDeck();
  bindDeck();
  bindOutput();
  emptyPages("Your PDF appears here.");
  if (window.claude && window.claude.hot && window.claude.hot.snapshot) window.claude.hot.snapshot(() => state);
  boot();
}
if (window.claude && window.claude.hot && window.claude.hot.ready) window.claude.hot.ready(start);
else start((window.claude && window.claude.hot && window.claude.hot.data) || {});
}
