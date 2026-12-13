#!/usr/bin/env node
// Build everything the browser needs to run pdfLaTeX offline:
//   site/engine/swiftlatexpdftex.{js,wasm}  patched SwiftLaTeX pdfTeX worker
//   site/tex/texmf.pack.gz                  LaTeX format + only the TeX files Bomberino uses
//
// Needs Node >= 18, a local TeX Live (kpsewhich) and Python 3.
//   node tools/texpack/build.cjs all
// Steps (each runs in its own process, because the engine caches files):
//   engine  download + patch the upstream worker
//   fmt     dump the LaTeX format with the WASM engine (English hyphenation only)
//   record  compile sample documents, record every file the engine asks for
//   pack    write texmf.pack.gz from the recorded list (pdftex.map trimmed)
//   verify  compile every sample again using ONLY the pack
'use strict';
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const { execFileSync, spawnSync } = require('child_process');
const { loadEngine } = require('./engine-node.cjs');

const ROOT = path.resolve(__dirname, '../..');
const SITE = path.join(ROOT, 'site');
const BUILD = path.join(__dirname, 'build');
const UPSTREAM = path.join(__dirname, 'upstream');
const UPSTREAM_URL = 'https://github.com/SwiftLaTeX/SwiftLaTeX/releases/download/v20022022/20-02-2022.zip';
const SAMPLES = path.join(BUILD, 'samples');
const PYTHON = process.env.PYTHON || 'python3';

const KPSE_FORMATS = {
  3: 'tfm', 10: 'fmt', 11: 'map', 26: 'tex', 32: 'type1 fonts', 33: 'vf', 44: 'enc files',
  48: 'pdftex config', 39: 'other text files', 40: 'other binary files',
};

function kpsewhich(format, name) {
  const tries = [];
  if (KPSE_FORMATS[format]) tries.push([`-format=${KPSE_FORMATS[format]}`, name]);
  tries.push([name]);
  if (format === 26 && !path.extname(name)) tries.push([`${name}.tex`]);
  for (const args of tries) {
    try {
      const out = execFileSync('kpsewhich', args, { encoding: 'utf8' }).trim();
      if (out) return out.split('\n')[0];
    } catch (_) { /* not found */ }
  }
  return null;
}

// Local overrides win over TeX Live: our language.dat and the dumped format.
function localResolver(format, name) {
  for (const dir of [path.join(__dirname, 'override'), BUILD]) {
    const p = path.join(dir, name);
    if (fs.existsSync(p)) return p;
  }
  return kpsewhich(format, name);
}

const enginePath = () => path.join(UPSTREAM, 'swiftlatexpdftex.js');

// ------------------------------------------------------------------ steps

function stepEngine() {
  if (!fs.existsSync(enginePath())) {
    fs.mkdirSync(UPSTREAM, { recursive: true });
    const zip = path.join(UPSTREAM, 'release.zip');
    execFileSync('curl', ['-sSL', '-o', zip, UPSTREAM_URL]);
    execFileSync('unzip', ['-o', '-q', zip, 'swiftlatexpdftex.js', 'swiftlatexpdftex.wasm', '-d', UPSTREAM]);
  }
  let js = fs.readFileSync(enginePath(), 'utf8');
  const patch = (from, to) => {
    if (js.split(from).length !== 2) throw new Error(`patch anchor not unique: ${from}`);
    js = js.replace(from, to);
  };
  // 1. offline mode: never fall back to the (dead) SwiftLaTeX TeX Live server.
  patch('const remote_url=self.texlive_endpoint+"pdftex/"+cacheKey;',
    'if(self.offline){texlive404_cache[cacheKey]=1;return 0}const remote_url=self.texlive_endpoint+"pdftex/"+cacheKey;');
  patch('const remote_url=self.texlive_endpoint+"pdftex/pk/"+cacheKey;',
    'if(self.offline){pk404_cache[cacheKey]=1;return 0}const remote_url=self.texlive_endpoint+"pdftex/pk/"+cacheKey;');
  // 2. "preload" command: unpack texmf.pack into the engine's file cache.
  patch('else if(cmd==="grace"){', 'else if(cmd==="preload"){preloadRoutine(data["pack"])}else if(cmd==="grace"){');
  patch('let texlive404_cache={};', `${PRELOAD_ROUTINE}let texlive404_cache={};`);
  // 3. no BibTeX pass after every compile (Bomberino never cites).
  patch('let status=_compileLaTeX();if(status===0){let pdfArrayBuffer=null;_compileBibtex();',
    'let status=_compileLaTeX();if(status===0){let pdfArrayBuffer=null;');
  const outDir = path.join(SITE, 'engine');
  fs.mkdirSync(outDir, { recursive: true });
  fs.writeFileSync(path.join(outDir, 'swiftlatexpdftex.js'),
    `/* SwiftLaTeX pdfTeX worker, ${UPSTREAM_URL}\n * patched by tools/texpack/build.cjs: offline mode, "preload" command, no BibTeX pass. */\n${js}`);
  fs.copyFileSync(path.join(UPSTREAM, 'swiftlatexpdftex.wasm'), path.join(outDir, 'swiftlatexpdftex.wasm'));
  console.log('engine: patched worker written to site/engine/');
}

// Runs inside the worker. Pack layout: "BTXP", u32 LE index length, JSON
// index [[kpseKey, fileName, size], ...], then the files back to back.
const PRELOAD_ROUTINE = `function preloadRoutine(buffer){const bytes=new Uint8Array(buffer);const view=new DataView(buffer);const n=view.getUint32(4,true);const index=JSON.parse(new TextDecoder().decode(bytes.subarray(8,8+n)));let offset=8+n;for(const [key,name,size] of index){const savepath=TEXCACHEROOT+"/"+name;FS.writeFile(savepath,bytes.subarray(offset,offset+size));texlive200_cache[key]=savepath;offset+=size}self.offline=true;self.postMessage({"result":"ok","cmd":"preload","count":index.length})}`;

async function stepFmt() {
  const eng = loadEngine(enginePath(), localResolver);
  await eng.ready;
  const r = await eng.call('compileformat');
  fs.mkdirSync(BUILD, { recursive: true });
  fs.writeFileSync(path.join(BUILD, 'fmt.log'), r.log || '');
  if (r.result !== 'ok') throw new Error('format generation failed, see build/fmt.log');
  fs.writeFileSync(path.join(BUILD, 'swiftlatexpdftex.fmt'), Buffer.from(r.pdf));
  console.log(`fmt: ${(r.pdf.byteLength / 1e6).toFixed(1)} MB`);
}

function texInputs() {
  return {
    'decla.tex': fs.readFileSync(path.join(SITE, 'tex', 'decla.tex'), 'utf8'),
    'logo.png': new Uint8Array(fs.readFileSync(path.join(SITE, 'tex', 'logo.png'))),
  };
}

async function compileAll(eng, outDir) {
  const docs = fs.readdirSync(SAMPLES).filter((f) => f.endsWith('.tex')).sort();
  const inputs = texInputs();
  let failed = 0;
  const t0 = Date.now();
  for (const doc of docs) {
    const r = await eng.compile({ ...inputs, 'main.tex': fs.readFileSync(path.join(SAMPLES, doc), 'utf8') });
    if (r.result !== 'ok') {
      failed += 1;
      fs.writeFileSync(path.join(outDir, doc.replace('.tex', '.log')), r.log || '');
      console.log(`  FAILED ${doc}`);
    } else if (outDir) {
      fs.writeFileSync(path.join(outDir, doc.replace('.tex', '.pdf')), Buffer.from(r.pdf));
    }
  }
  console.log(`  ${docs.length} documents, ${failed} failed, ${((Date.now() - t0) / docs.length).toFixed(0)} ms/doc`);
  return failed;
}

async function stepRecord() {
  fs.rmSync(SAMPLES, { recursive: true, force: true });
  execFileSync(PYTHON, [path.join(__dirname, 'samples.py'), SAMPLES], { stdio: 'inherit' });
  const eng = loadEngine(enginePath(), localResolver);
  await eng.ready;
  const outDir = path.join(BUILD, 'record');
  fs.mkdirSync(outDir, { recursive: true });
  const failed = await compileAll(eng, outDir);
  const found = [...eng.requests].filter(([, p]) => p).map(([key, p]) => ({ key, path: p }));
  fs.writeFileSync(path.join(BUILD, 'requests.json'), JSON.stringify(found, null, 1));
  console.log(`record: ${found.length} files used`);
  if (failed) throw new Error('some samples failed to compile');
}

function trimmedMap(mapPath, tfmNames) {
  const keep = fs.readFileSync(mapPath, 'utf8').split('\n')
    .filter((line) => tfmNames.has(line.split(/\s+/)[0]));
  return Buffer.from(keep.join('\n') + '\n');
}

function stepPack() {
  const found = JSON.parse(fs.readFileSync(path.join(BUILD, 'requests.json'), 'utf8'));
  const tfmNames = new Set(found.filter((f) => f.key.startsWith('3/')).map((f) => f.key.slice(2)));
  const names = new Set();
  const index = [];
  const blobs = [];
  for (const { key, path: p } of found.sort((a, b) => a.key.localeCompare(b.key))) {
    const name = key.split('/').slice(1).join('/');
    if (names.has(name)) throw new Error(`duplicate file name in pack: ${name}`);
    names.add(name);
    const data = key === '11/pdftex.map' ? trimmedMap(p, tfmNames) : fs.readFileSync(p);
    index.push([key, name, data.length]);
    blobs.push(data);
  }
  const json = Buffer.from(JSON.stringify(index));
  const head = Buffer.alloc(8);
  head.write('BTXP', 0, 'ascii');
  head.writeUInt32LE(json.length, 4);
  const raw = Buffer.concat([head, json, ...blobs]);
  const gz = zlib.gzipSync(raw, { level: 9 });
  fs.writeFileSync(path.join(SITE, 'tex', 'texmf.pack.gz'), gz);
  console.log(`pack: ${index.length} files, ${(raw.length / 1e6).toFixed(1)} MB raw, ${(gz.length / 1e6).toFixed(2)} MB gzipped`);
}

async function stepVerify() {
  // Unpack to a temp dir and resolve ONLY from it: proves the pack is complete.
  const raw = zlib.gunzipSync(fs.readFileSync(path.join(SITE, 'tex', 'texmf.pack.gz')));
  const n = raw.readUInt32LE(4);
  const index = JSON.parse(raw.subarray(8, 8 + n).toString());
  const dir = path.join(BUILD, 'unpacked');
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  const byKey = new Map();
  let off = 8 + n;
  for (const [key, name, size] of index) {
    fs.writeFileSync(path.join(dir, name), raw.subarray(off, off + size));
    byKey.set(key, path.join(dir, name));
    off += size;
  }
  const eng = loadEngine(enginePath(), (format, name) => byKey.get(`${format}/${name}`) || null);
  await eng.ready;
  const outDir = path.join(BUILD, 'verify');
  fs.rmSync(outDir, { recursive: true, force: true });
  fs.mkdirSync(outDir, { recursive: true });
  const failed = await compileAll(eng, outDir);
  const missing = [...eng.requests].filter(([, p]) => !p).map(([k]) => k);
  console.log(`verify: lookups not in pack (fine if TeX probes optional files): ${missing.join(' ') || 'none'}`);
  if (failed) throw new Error('pack is incomplete');
}

// ------------------------------------------------------------------ main

const STEPS = { engine: stepEngine, fmt: stepFmt, record: stepRecord, pack: stepPack, verify: stepVerify };
const step = process.argv[2];
if (step === 'all') {
  for (const s of ['engine', 'fmt', 'record', 'pack', 'verify']) {
    console.log(`== ${s}`);
    const r = spawnSync(process.execPath, [__filename, s], { stdio: 'inherit' });
    if (r.status !== 0) process.exit(r.status || 1);
  }
} else if (STEPS[step]) {
  Promise.resolve(STEPS[step]()).then(() => process.exit(0), (e) => { console.error(e.message || e); process.exit(1); });
} else {
  console.error('usage: node tools/texpack/build.cjs all|engine|fmt|record|pack|verify');
  process.exit(2);
}
