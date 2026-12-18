// Drive strike.html in headless Chrome: stills, a frame-by-frame recording, and a frame-time run.
// node record.mjs stills 0.2,0.4,...   |   node record.mjs film   |   node record.mjs perf [gpu]
// Serves this folder itself on 127.0.0.1 and never opens a window.
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { readFile, writeFile, mkdir, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { extname, join, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
const HERE = dirname(fileURLToPath(import.meta.url));
const [mode = "stills", arg = "", arg2 = ""] = process.argv.slice(2);
const W = 1280, H = 800;
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".png": "image/png", ".jpg": "image/jpeg", ".mp4": "video/mp4", ".webp": "image/webp" };
const server = createServer(async (q, r) => { try { const p = join(HERE, decodeURIComponent(new URL(q.url, "http://x").pathname)); if (!p.startsWith(HERE)) throw 0; const body = await readFile(p); r.writeHead(200, { "content-type": TYPES[extname(p)] || "application/octet-stream" }); r.end(body); } catch { r.writeHead(404); r.end(); } });
await new Promise(ok => server.listen(0, "127.0.0.1", ok));
const port = server.address().port;
const PROFILE = join(tmpdir(), `strike-chrome-${process.pid}`);
const gpu = (mode === "perf" && arg === "gpu") || !!process.env.GPU;
const flags = ["--headless=new", "--no-first-run", "--no-default-browser-check", "--hide-scrollbars", "--mute-audio", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows", `--window-size=${W},${H}`, "--remote-debugging-port=0", `--user-data-dir=${PROFILE}`,
  ...(gpu ? ["--enable-gpu", "--ignore-gpu-blocklist", "--use-angle=gl-egl"] : ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]), "about:blank"];
const env = { ...process.env }; delete env.WAYLAND_DISPLAY; delete env.DISPLAY;
const chrome = spawn("chromium", flags, { env, stdio: ["ignore", "ignore", "pipe"] });
const wsUrl = await new Promise((ok, no) => { let buf = ""; chrome.stderr.on("data", d => { buf += d; const m = buf.match(/DevTools listening on (ws:\S+)/); if (m) ok(m[1]); }); setTimeout(() => no(new Error("chrome did not start: " + buf.slice(-800))), 20000); });
const http = wsUrl.replace("ws://", "http://").replace(/\/devtools.*/, "");
const tabs = await (await fetch(`${http}/json/list`)).json();
const ws = new WebSocket(tabs.find(t => t.type === "page").webSocketDebuggerUrl);
await new Promise(ok => ws.onopen = ok);
let id = 0; const waiting = new Map();
ws.onmessage = m => { const d = JSON.parse(m.data); if (waiting.has(d.id)) { waiting.get(d.id)(d); waiting.delete(d.id); } };
const cdp = (method, params = {}) => new Promise(ok => { const i = ++id; waiting.set(i, ok); ws.send(JSON.stringify({ id: i, method, params })); });
const js = async (expression) => { const r = await cdp("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true }); if (r.result?.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0, 600)); return r.result?.result?.value; };
await cdp("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false });
await cdp("Page.enable"); await cdp("Runtime.enable");
const logs = []; ws.addEventListener("message", m => { const d = JSON.parse(m.data); if (d.method === "Runtime.consoleAPICalled") logs.push(d.params.args.map(a => a.value).join(" ")); if (d.method === "Runtime.exceptionThrown") logs.push("EXC " + JSON.stringify(d.params.exceptionDetails).slice(0, 500)); });
const q = mode === "perf" ? "perf" : "record";
await cdp("Page.navigate", { url: `http://127.0.0.1:${port}/strike.html?${q}${process.env.NOAA ? "&noaa" : ""}${process.env.REDUCED ? "&reduced=1" : ""}${process.env.Q ? "&" + process.env.Q : ""}` });
for (let i = 0; i < 200; i++) { if (await js("!!(window.STRIKE && STRIKE.ready)").catch(() => false)) break; await new Promise(r => setTimeout(r, 100)); if (i === 199) { console.error(logs.join("\n")); throw new Error("never ready"); } }
const shot = async (file) => { const t0 = Date.now(); const jpg = file.endsWith(".jpg"); const r = await cdp("Page.captureScreenshot", jpg ? { format: "jpeg", quality: 94, optimizeForSpeed: true } : { format: "png", optimizeForSpeed: true }); if (process.env.TIMING) console.error("shot ms", Date.now() - t0); await writeFile(file, Buffer.from(r.result.data, "base64")); };
if (mode === "page") { // a look at the workshop page itself, with the live player running in it
  await cdp("Page.navigate", { url: `http://127.0.0.1:${port}/workshop.html` }); await new Promise(r => setTimeout(r, 2500));
  for (const [i, sel] of (arg || "#sec-play").split(",").entries()) { await js(`document.querySelector(${JSON.stringify(sel)}).scrollIntoView({block:"start"})`); await new Promise(r => setTimeout(r, 1200)); await shot(resolve(HERE, arg2 || ".", `page-${i}.png`)); }
  ws.close(); chrome.kill(); server.close(); await new Promise(r => setTimeout(r, 500)); await rm(PROFILE, { recursive: true, force: true }); process.exit(0);
}
try {
  if (mode === "eval") { console.log(JSON.stringify(await js(arg))); } else
  if (mode === "stills") {
    const out = resolve(HERE, arg2 || "media/stills"); await mkdir(out, { recursive: true });
    for (const t of arg.split(",").filter(Boolean)) { const b64 = await js(`STRIKE.capture(${t})`); await writeFile(join(out, `t${Number(t).toFixed(2)}.jpg`), Buffer.from(b64, "base64")); }
  } else if (mode === "film") {
    const out = resolve(HERE, arg || "/tmp/strike-frames"); await mkdir(out, { recursive: true });
    const end = await js("STRIKE.END"), fps = 60, n = Math.round(end * fps) + 12;
    for (let i = 0; i <= n; i++) { const b64 = await js(`STRIKE.capture(${Math.min(end, i / fps)})`); await writeFile(join(out, `f${String(i).padStart(4, "0")}.jpg`), Buffer.from(b64, "base64")); }
    console.log(JSON.stringify({ frames: n + 1, end }));
  } else if (mode === "perf") {
    const info = await js(`(()=>{const gl=STRIKE.renderer.getContext();const e=gl.getExtension('WEBGL_debug_renderer_info');return e?gl.getParameter(e.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER)})()`);
    // draw every 1/60 s of the sequence three times over, each frame synced to the GPU with a 1-pixel read
    const r = await js(`(async()=>{const s=STRIKE; s.stats.ms.length=s.stats.js.length=s.stats.gl.length=0; for(let k=0;k<3;k++) for(let i=0;i<=Math.round(s.END*60);i++){ s.seek(i/60); }
      const sum=x=>{const a=x.slice().sort((p,q)=>p-q); return {mean:+(a.reduce((p,q)=>p+q,0)/a.length).toFixed(2), p50:+a[a.length>>1].toFixed(2), p95:+a[Math.floor(a.length*.95)].toFixed(2), max:+a[a.length-1].toFixed(2)}};
      return {n:s.stats.ms.length, frame:sum(s.stats.ms), js:sum(s.stats.js), gpu:sum(s.stats.gl)} })()`);
    const counts = await js("STRIKE.counts"); console.error(JSON.stringify(counts));
    const calls = await js(`(()=>{const o={};for(const t of [0.5,1.3,1.7,2.3,3.0,3.3]){STRIKE.seek(t);const i=STRIKE.renderer.info.render;o[t]=[i.calls,i.triangles]}return o})()`);
    console.log(JSON.stringify({ renderer: info, ...r, callsAndTriangles: calls }));
  }
  if (logs.length) console.error(logs.join("\n"));
} finally { ws.close(); chrome.kill(); server.close(); await new Promise(r => setTimeout(r, 500)); await rm(PROFILE, { recursive: true, force: true }); }
