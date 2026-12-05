'use strict';
/* vela-host — on-TV host for the Vela web build.
 *
 * Serves the exported dist tree from /APPS/vela-dist at /vela/* (SPA
 * fallback for extensionless paths) and reverse-proxies the Ether API
 * (/vela/v0/) and the server-delivered player bundle (/vela/player/) to
 * UPSTREAM over TLS. Same-origin by design: a release build treats the
 * page origin as its Ether server, so no CORS and no absolute URLs needed.
 *
 * Run standalone: phoenix /APPS/vela-host/vela-host.js   (postinst start)
 * Run as service: services/vela_host/index.js requires this file in start()
 * so the phoenix service manager owns boot + restart.
 */
const http = require('http');
const https = require('https');
const fs = require('fs');
const path = require('path');

const ROOT = '/APPS/vela-dist';
const ADDR = '127.0.0.1';
const PORT = 8771;
const UPSTREAM = { host: 'vela.spiritnetworks.org', port: 443 };
// Same-origin prefixes owned by the server, not by the static bundle.
const PROXY = ['/vela/v0/', '/vela/player/'];

const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'application/javascript',
  '.css': 'text/css', '.json': 'application/json', '.map': 'application/json',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.webp': 'image/webp', '.gif': 'image/gif', '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon', '.woff': 'font/woff', '.woff2': 'font/woff2',
  '.ttf': 'font/ttf', '.otf': 'font/otf', '.wasm': 'application/wasm',
  '.m3u8': 'application/vnd.apple.mpegurl', '.mp4': 'video/mp4',
  '.txt': 'text/plain; charset=utf-8', '.xml': 'text/xml'
};

const HOP = {
  'connection': 1, 'keep-alive': 1, 'proxy-authenticate': 1,
  'proxy-authorization': 1, 'te': 1, 'trailer': 1,
  'transfer-encoding': 1, 'upgrade': 1, 'host': 1
};

function log(m) {
  try { fs.appendFileSync('/tmp/vela-host.log', new Date().toISOString() + ' ' + m + '\n'); } catch (e) {}
}

function proxied(p) {
  for (let i = 0; i < PROXY.length; i++) if (p.indexOf(PROXY[i]) === 0) return true;
  return false;
}

function proxy(req, res) {
  const headers = {};
  for (const k in req.headers) if (!HOP[k.toLowerCase()]) headers[k] = req.headers[k];
  headers['host'] = UPSTREAM.host;
  const up = https.request({
    host: UPSTREAM.host, port: UPSTREAM.port,
    path: req.url, method: req.method, headers: headers, timeout: 60000
  }, function (ur) {
    const rh = {};
    for (const k in ur.headers) if (!HOP[k.toLowerCase()]) rh[k] = ur.headers[k];
    res.writeHead(ur.statusCode || 502, rh);
    ur.pipe(res);
  });
  up.on('timeout', function () { up.destroy(new Error('upstream timeout')); });
  up.on('error', function (e) {
    log('proxy error ' + req.url + ': ' + e.message);
    if (!res.headersSent) res.writeHead(502);
    res.end();
  });
  req.pipe(up);
}

function send(res, code, body) { res.writeHead(code); res.end(body); }

function serve(req, res) {
  const url = (req.url || '/').split('?')[0];
  let p;
  try { p = decodeURIComponent(url); } catch (e) { return send(res, 400); }
  if (proxied(p)) return proxy(req, res);
  if (req.method !== 'GET' && req.method !== 'HEAD') return send(res, 405);
  if (p === '/' || p === '/vela' || p === '/vela/') p = '/vela/index.html';
  if (p.indexOf('/vela/') !== 0) return send(res, 404);
  const rel = p.slice(6);                       // strip "/vela/"
  const file = path.join(ROOT, path.normalize(rel).replace(/^(\.\.[\/\\])+/, ''));
  if (file.indexOf(ROOT) !== 0) return send(res, 403);
  fs.stat(file, function (err, st) {
    if (err || !st.isFile()) {
      // Missing real asset (has an extension): 404, not the SPA shell.
      if (path.basename(rel).indexOf('.') >= 0) return send(res, 404);
      return serveStatic(path.join(ROOT, 'index.html'), res);
    }
    serveStatic(file, res);
  });
}

function serveStatic(file, res) {
  fs.stat(file, function (err, st) {
    if (err) return send(res, 404);
    res.writeHead(200, {
      'Content-Type': MIME[path.extname(file).toLowerCase()] || 'application/octet-stream',
      'Cache-Control': 'no-cache',
      'Content-Length': st.size
    });
    fs.createReadStream(file).on('error', function () { res.end(); }).pipe(res);
  });
}

function start() {
  if (global.__velaHostServer) return global.__velaHostServer;
  const server = http.createServer(serve);
  server.listen(PORT, ADDR, function () { log('vela-host listening on ' + ADDR + ':' + PORT); });
  server.on('error', function (e) { log('server error: ' + e); });
  global.__velaHostServer = server;
  return server;
}

function stop() {
  try { if (global.__velaHostServer) global.__velaHostServer.close(); } catch (e) {}
  global.__velaHostServer = undefined;
}

module.exports = { start: start, stop: stop };
// require.main is absent in this phoenix build, so standalone use is explicit:
// `phoenix vela-host.js` runs the file directly — argv[1] is this script's path.
const direct = process.argv && process.argv[1] && /vela-host\.js$/.test(process.argv[1]);
if (direct) {
  process.on('uncaughtException', function (e) { log('uncaught: ' + e); process.exit(1); });
  start();
}
