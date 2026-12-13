// Run the SwiftLaTeX pdfTeX worker (upstream build) inside Node.
//
// The worker asks for every TeX file with a synchronous XHR to
// "<endpoint>pdftex/<kpse-format>/<name>". Here a fake XMLHttpRequest answers
// through `resolver(format, name)`, which returns a file path or null, and
// every request is recorded so the build can pack exactly what was used.
'use strict';
const fs = require('fs');

function loadEngine(enginePath, resolver) {
  const requests = new Map(); // key -> path|null
  class XHR {
    open(_method, url) { this.url = url; }
    send() {
      const m = this.url.match(/pdftex\/(pk\/)?(\d+)\/(.+)$/);
      const key = `${m[2]}/${m[3]}`;
      const p = m[1] ? null : resolver(Number(m[2]), m[3]);
      if (!requests.has(key)) requests.set(key, p);
      if (!p) { this.status = 301; return; }
      const buf = fs.readFileSync(p);
      this.status = 200;
      this.response = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
      this.fileid = m[3];
    }
    getResponseHeader(h) { return h === 'fileid' || h === 'pkid' ? this.fileid : null; }
  }

  let pending = null;
  globalThis.self = globalThis;
  delete globalThis.fetch; // old Emscripten glue would try fetch() for the .wasm in Node
  globalThis.XMLHttpRequest = XHR;
  globalThis.postMessage = (msg) => { if (pending && msg.cmd !== 'writefile') pending(msg); };
  globalThis.close = () => {};
  const origLog = console.log;
  console.log = (...a) => { if (!String(a[0]).startsWith('Start downloading') && !String(a[0]).startsWith('TexLive File not')) origLog(...a); };

  const send = (cmd, extra = {}) => globalThis.onmessage({ data: { cmd, ...extra } });
  const call = (cmd, extra = {}) => new Promise((res) => { pending = res; send(cmd, extra); });
  const ready = new Promise((res) => { pending = res; });
  require(enginePath);

  async function compile(files, main = 'main.tex') {
    send('flushcache');
    for (const [name, data] of Object.entries(files)) send('writefile', { url: name, src: data });
    send('setmainfile', { url: main });
    return call('compilelatex');
  }
  return { ready, send, call, compile, requests };
}

module.exports = { loadEngine };
