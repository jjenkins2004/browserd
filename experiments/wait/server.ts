// The local site the cases run against: pages/ and the slow, streaming, redirecting, failing and pushing endpoints
// they call. Each port it listens on is one job slot's: Chrome allows 6 connections per host and port across all its
// tabs, so runs sharing a port would queue behind each other's slow requests. On each port it listens on 127.0.0.1
// and on localhost (::1), two sites to Chrome, so a page on one can frame a page on the other cross-site. Every
// response is no-store, so no run is served from another's cache.
import { createServer, type IncomingMessage, type ServerResponse, type Server } from 'node:http';
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { createConnection, type Socket } from 'node:net';
import { join, extname } from 'node:path';

const PAGES = join(import.meta.dirname, 'pages');
const TYPES: Record<string, string> = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css' };
// One second of silence, 8 kHz 8-bit mono, for media.html.
const WAV = (() => {
  const n = 8000, b = Buffer.alloc(44 + n, 128);
  b.write('RIFF', 0); b.writeUInt32LE(36 + n, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20);
  b.writeUInt16LE(1, 22); b.writeUInt32LE(8000, 24); b.writeUInt32LE(8000, 28); b.writeUInt16LE(1, 32); b.writeUInt16LE(8, 34);
  b.write('data', 36); b.writeUInt32LE(n, 40);
  return b;
})();
// An icon font for font.html: the one Playwright's trace viewer ships, so the bench carries no font of its own.
const FONT_DIR = join(import.meta.dirname, 'node_modules/playwright-core/lib/vite/traceViewer');
const FONT = readFileSync(join(FONT_DIR, readdirSync(FONT_DIR).find((f) => f.startsWith('codicon') && f.endsWith('.ttf'))!));
// A 1x1 transparent PNG.
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==', 'base64');
const WORDS = ['Albany', 'Alexandria', 'Allentown', 'Amarillo', 'Anaheim', 'Anchorage', 'Ann Arbor', 'Arlington', 'Atlanta',
  'Austin', 'New Haven', 'New London', 'New Orleans', 'New York', 'Newark', 'Newport News', 'Norfolk', 'Oakland'];

/** a is a slot's 127.0.0.1 origin, b its localhost one, refused an origin nothing listens on. */
export type Origins = { a: string; b: string; refused: string };
export type Site = { slots: Origins[]; marks: (run: string) => Record<string, number | string>; close: () => Promise<void> };

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** Starts the site on ports port, port + 1, ... one per slot. */
export async function start(port = 4470, slots = 1): Promise<Site> {
  const marks = new Map<string, Record<string, number | string>>();
  const sockets = new Set<Socket>();
  const jobs = new Map<string, number>();
  const note = (run: string | null, key: string, value: number | string) => {
    if (!run) return;
    marks.set(run, { ...marks.get(run), [key]: value });
  };

  async function handle(req: IncomingMessage, res: ServerResponse) {
    const url = new URL(req.url!, 'http://x');
    const q = url.searchParams;
    const ms = Number(q.get('ms') ?? 0);
    const run = q.get('run');
    const send = (status: number, type: string, body: string | Buffer, extra: Record<string, string> = {}) => {
      res.writeHead(status, { 'Content-Type': type, 'Cache-Control': 'no-store', ...extra });
      res.end(body);
    };
    const json = (body: unknown) => send(200, 'application/json', JSON.stringify(body), { 'Access-Control-Allow-Origin': '*' });
    const path = url.pathname;

    if (path.startsWith('/pages/')) {
      const file = join(PAGES, path.slice('/pages/'.length));
      if (!file.startsWith(PAGES) || !existsSync(file)) return send(404, 'text/plain', 'no such page');
      // A frame page records how Chrome labelled its request, to prove the frame is cross-site.
      if (path.includes('frame')) note(run, 'secFetchSite:' + path, String(req.headers['sec-fetch-site']));
      if (q.has('delay')) await wait(Number(q.get('delay')));
      return send(200, TYPES[extname(file)] ?? 'application/octet-stream', readFileSync(file));
    }
    switch (path) {
      case '/api/data': {
        await wait(ms);
        const n = Number(q.get('n') ?? 5);
        return json({ items: Array.from({ length: n }, (_, i) => `${q.get('label') ?? 'Result'} ${i + 1}`) });
      }
      case '/api/search': {
        await wait(ms);
        const term = (q.get('q') ?? '').toLowerCase();
        return json({ items: WORDS.filter((w) => w.toLowerCase().startsWith(term)) });
      }
      case '/api/poll':
        return json({ t: Date.now() });
      case '/api/longpoll': {
        // Held ms ms, as a long poll is; dropped with no answer when the page goes away.
        const timer = setTimeout(() => json({ t: Date.now() }), ms);
        res.on('close', () => clearTimeout(timer));
        return;
      }
      case '/api/stream': {
        const chunks = Number(q.get('chunks') ?? 6);
        res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' });
        for (let i = 0; i < chunks && !res.destroyed; i++) {
          await wait(ms / chunks);
          res.write(`Part ${i + 1} of the answer. `);
        }
        return res.end();
      }
      case '/api/upload': {
        for await (const _ of req);
        await wait(ms);
        const id = Math.random().toString(36).slice(2);
        jobs.set(id, Number(q.get('polls') ?? 2));
        return json({ job: id });
      }
      case '/api/job': {
        await wait(ms);
        const left = (jobs.get(q.get('id')!) ?? 1) - 1;
        jobs.set(q.get('id')!, left);
        return json(left > 0 ? { done: false } : { done: true, name: 'Ada Lovelace', email: 'ada@example.com', city: 'London' });
      }
      case '/img':
        await wait(ms);
        // With w and h, an image of that size, so its arrival moves what is below it.
        if (q.has('w')) return send(200, 'image/svg+xml', `<svg xmlns="http://www.w3.org/2000/svg" width="${q.get('w')}" height="${q.get('h')}"><rect width="100%" height="100%" fill="teal"/></svg>`);
        return send(200, 'image/png', PNG);
      case '/css':
        await wait(ms);
        return send(200, 'text/css', '#panel { display: grid; grid-template-columns: repeat(3, 1fr); padding: 2em; }');
      case '/font':
        await wait(ms);
        return send(200, 'font/ttf', FONT);
      case '/media':
        await wait(ms);
        return send(200, 'audio/wav', WAV);
      case '/collect':
        await wait(ms);
        res.writeHead(204, { 'Cache-Control': 'no-store' });
        return res.end();
      case '/api/sse': {
        // n parts over ms ms, then the stream stays open until the page goes away.
        res.writeHead(200, { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-store' });
        const n = Number(q.get('n') ?? 5);
        for (let i = 1; i <= n && !res.destroyed; i++) {
          await wait(ms / n);
          res.write(`data: Part ${i} of the answer.\n\n`);
        }
        return;
      }
      case '/redirect': {
        await wait(ms);
        const hops = Number(q.get('hops') ?? 1);
        const next = new URLSearchParams(q);
        next.set('hops', String(hops - 1));
        res.writeHead(302, { Location: hops > 1 ? '/redirect?' + next : q.get('to')!, 'Cache-Control': 'no-store' });
        return res.end();
      }
      case '/status': {
        await wait(ms);
        const code = Number(q.get('code'));
        return send(code, 'text/html; charset=utf-8',
          `<!doctype html><title>${code}</title><h1>Error ${code}</h1><p>The page could not be shown.</p>` +
          `<script>addEventListener('load', () => { window.__waitDone = Date.now(); });</script>`);
      }
      case '/hang':
        // Headers and the start of the page, then nothing: the document never finishes loading.
        res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
        res.write('<!doctype html><title>Report</title><h1>Loading report...</h1>' +
          '<script>window.__waitDone = Date.now();</script>' + ' '.repeat(2048));
        return;
      case '/download':
        await wait(ms);
        note(run, 'download', Date.now());
        return send(200, 'text/csv', 'a,b\n1,2\n', { 'Content-Disposition': 'attachment; filename="report.csv"' });
      case '/favicon.ico':
        res.writeHead(204);
        return res.end();
    }
    send(404, 'text/plain', 'not found');
  }

  // A minimal WebSocket: the handshake, then a short text frame every 700 ms until the socket closes; with ?reply=ms,
  // instead an answer ms ms after each text frame the page sends.
  function upgrade(req: IncomingMessage, socket: Socket) {
    if (!req.url!.startsWith('/ws')) return socket.destroy();
    const accept = createHash('sha1').update(req.headers['sec-websocket-key'] + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
    socket.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${accept}\r\n\r\n`);
    const frame = (value: unknown) => {
      const body = Buffer.from(JSON.stringify(value));
      socket.write(Buffer.concat([Buffer.from([0x81, body.length]), body]));
    };
    const reply = new URL(req.url!, 'http://x').searchParams.get('reply');
    const timers: NodeJS.Timeout[] = [];
    let n = 0;
    if (reply === null) timers.push(setInterval(() => frame({ n: ++n }), 700));
    socket.on('data', (d) => {
      if ((d[0] & 0x0f) === 8) socket.end();
      if ((d[0] & 0x0f) === 1 && reply !== null) timers.push(setTimeout(() => frame({ answer: 'Your order ships Tuesday.' }), Number(reply)));
    });
    const stop = () => timers.forEach(clearTimeout);
    socket.on('close', stop);
    socket.on('error', stop);
  }

  const servers: Server[] = [];
  const ports = Array.from({ length: slots }, (_, i) => port + i);
  for (const [p, host] of ports.flatMap((p) => [[p, '127.0.0.1'], [p, '::1']] as const)) {
    const server = createServer((req, res) => {
      handle(req, res).catch((e) => { if (!res.headersSent) res.writeHead(500); res.end(String(e)); });
    });
    server.on('connection', (s) => { sockets.add(s); s.on('close', () => sockets.delete(s)); });
    server.on('upgrade', upgrade);
    await new Promise<void>((resolve, reject) => { server.once('error', reject); server.listen(p, host, resolve); });
    servers.push(server);
  }
  const refusedPort = port + 99;
  await new Promise<void>((resolve, reject) => {
    const probe = createConnection(refusedPort, '127.0.0.1');
    probe.on('connect', () => { probe.destroy(); reject(new Error(`port ${refusedPort} is in use; the refused case needs it closed`)); });
    probe.on('error', () => resolve());
  });
  return {
    slots: ports.map((p) => ({ a: `http://127.0.0.1:${p}`, b: `http://localhost:${p}`, refused: `http://127.0.0.1:${refusedPort}` })),
    marks: (run) => marks.get(run) ?? {},
    close: async () => {
      for (const s of sockets) s.destroy();
      await Promise.all(servers.map((s) => new Promise((r) => s.close(r))));
    },
  };
}

if (import.meta.main) {
  const site = await start(Number(process.argv[2] ?? 4470));
  console.log(`serving ${site.slots[0].a}/pages/ and ${site.slots[0].b}/pages/; Ctrl-C stops`);
}
