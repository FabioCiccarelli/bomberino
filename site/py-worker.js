// Python side of Bomberino: Pyodide + the solver / LaTeX-writer package in site/py.
// Messages in:  {id, op: "solve"|"lucky", payload} or {id, op: "zip", tex}
// Messages out: {type: "stage", stage} while booting, {type: "ready"}, {type: "fatal", error},
//               {id, result} or {id, error}
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.29.5/full/";
// Appended to served text files (.py, .tex) on hosts that only serve .txt; see FILES in app.js.
const SUFFIX = decodeURIComponent(self.location.hash.slice(1));
let api = null;
// Revalidate with the server on every load (a 304 when unchanged), so a new
// deploy is picked up at once instead of after the browser's cache expires.
const get = (url) => fetch(url, { cache: "no-cache" });

const booted = (async () => {
  postMessage({ type: "stage", stage: "runtime" });
  importScripts(PYODIDE + "pyodide.js");
  const py = await loadPyodide({ indexURL: PYODIDE });
  postMessage({ type: "stage", stage: "modules" });
  const files = await (await get("py/manifest.json")).json();
  const sources = await Promise.all(files.map(async (f) => {
    const r = await get("py/" + f + SUFFIX);
    if (!r.ok) throw new Error(`py/${f}: HTTP ${r.status}`);
    return r.text();
  }));
  const assets = await Promise.all(["decla.tex" + SUFFIX, "logo.png"].map(async (f) => new Uint8Array(await (await get("tex/" + f)).arrayBuffer())));
  // Same layout as the repo: /app/py/<package>, /app/tex/<assets> (utils/bundle.py relies on it).
  const mkdirs = (dir) => dir.split("/").reduce((acc, part) => {
    const p = acc + "/" + part;
    if (part && !py.FS.analyzePath(p).exists) py.FS.mkdir(p);
    return p;
  }, "");
  files.forEach((f, i) => {
    mkdirs("/app/py/" + f.split("/").slice(0, -1).join("/"));
    py.FS.writeFile("/app/py/" + f, sources[i]);
  });
  mkdirs("/app/tex");
  py.FS.writeFile("/app/tex/decla.tex", assets[0]);
  py.FS.writeFile("/app/tex/logo.png", assets[1]);
  py.runPython("import sys; sys.path.insert(0, '/app/py')");
  api = py.pyimport("api");
  postMessage({ type: "ready" });
})().catch((e) => {
  postMessage({ type: "fatal", error: String(e && e.message || e) });
  throw e;
});

onmessage = async ({ data }) => {
  const { id, op } = data;
  try {
    await booted;
    if (op === "solve" || op === "lucky") {
      postMessage({ id, result: JSON.parse(api[op](JSON.stringify(data.payload))) });
    } else if (op === "zip") {
      const proxy = api.zip_sources(data.tex);
      const bytes = proxy.toJs();
      proxy.destroy();
      postMessage({ id, result: bytes }, [bytes.buffer]);
    } else {
      throw new Error("unknown op " + op);
    }
  } catch (e) {
    postMessage({ id, error: String(e && e.message || e) });
  }
};
