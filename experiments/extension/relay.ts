// The relay between the extension and the tests, on 127.0.0.1:9400 (config.ts). Run it with `node relay.ts` and leave it running.
//
//   /control        the extension's standing socket, one per browser profile: requests to it, answers from it
//   /session/<n>    a session's CDP, opened by the extension when asked
//   /cdp/<browser>  a client's end of a new session, for Playwright's connectOverCDP; the two are piped together
//   /ask/<browser>  one request to the extension (POST its JSON), answered with the extension's answer
//   /quiet/<browser>  holds back that profile's ping for ?ms=, or until it reconnects, for the test that needs none (e1b)
//   /browsers       the profiles connected now
//
// Every address needs the token. The extension's sockets must also carry its Origin and everything else none, so no
// web page can use the relay.

import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import http from 'node:http';
import { join } from 'node:path';
import { WebSocketServer, type WebSocket } from 'ws';
import { ADDRESS, TOKEN } from './config.ts';

const { host, port } = new URL(ADDRESS);
const { key } = JSON.parse(readFileSync(join(import.meta.dirname, 'extension/manifest.json'), 'utf8'));
// Chrome's extension id: the first 16 bytes of the key's SHA-256, each hex digit written as a letter from a.
const ID = createHash('sha256').update(Buffer.from(key, 'base64')).digest('hex').slice(0, 32)
    .replace(/./g, digit => String.fromCharCode(97 + parseInt(digit, 16)));
const PING_EVERY = 20_000; // Chrome stops a service worker idle for 30 s

type Browser = { id: string, since: string, quietUntil?: number, ask(request: object): Promise<any> };
const browsers = new Map<string, Browser>();
const waiting = new Map<string, WebSocket>(); // clients whose session the extension has not opened yet, by its path
let sessions = 0;

function control(socket: WebSocket): void {
  const answers = new Map<number, { resolve(value: any): void, reject(error: Error): void }>();
  let asked = 0;
  let browser: Browser | undefined;
  const ask = (request: object) => new Promise<any>((resolve, reject) => {
    answers.set(++asked, { resolve, reject });
    socket.send(JSON.stringify({ ...request, id: asked }));
  });
  const ping = setInterval(() => {
    if (Date.now() > (browser?.quietUntil ?? 0))
      ask({ do: 'ping' }).catch(() => {});
  }, PING_EVERY);
  socket.on('message', data => {
    const message = JSON.parse(data.toString());
    if (message.hello) {
      browser = { ...message.hello, since: new Date().toISOString(), ask } as Browser;
      browsers.set(browser.id, browser);
      console.log(`${browser.since} connected ${browser.id}`); // dev.ts waits for this line
      return;
    }
    const answer = answers.get(message.id);
    answers.delete(message.id);
    if (message.error)
      answer?.reject(new Error(message.error));
    else
      answer?.resolve(message.result);
  });
  socket.on('close', () => {
    clearInterval(ping);
    for (const { reject } of answers.values())
      reject(new Error('the extension disconnected'));
    if (browser && browsers.get(browser.id) === browser)
      browsers.delete(browser.id);
    console.log(`${new Date().toISOString()} disconnected ${browser?.id}`);
  });
}

function pipe(client: WebSocket, extension: WebSocket): void {
  for (const [from, to] of [[client, extension], [extension, client]]) {
    from.on('message', data => to.send(data.toString()));
    from.on('close', () => to.close());
  }
  client.resume();
}

async function startSession(client: WebSocket, browser: Browser): Promise<void> {
  client.pause(); // what it sends before the extension's end is open waits in the socket
  const path = `/session/${++sessions}`;
  waiting.set(path, client);
  await browser.ask({ do: 'session', path }).catch(error => {
    client.close(1011, error.message);
    client.resume(); // or it never reads the client's half of the close
  });
  waiting.delete(path);
}

// A request's address, or the relay's own for one that cannot be read, such as `//`.
const address = (request: http.IncomingMessage) => URL.parse(request.url!, ADDRESS) ?? new URL(ADDRESS);

// Whether a request has the token, this host, and the Origin its address takes: the extension's on its sockets, none
// elsewhere.
const allowed = (request: http.IncomingMessage, origin?: string) =>
  request.headers.origin === origin && request.headers.host === host && address(request).searchParams.get('token') === TOKEN;

const server = http.createServer(async (request, response) => {
  const { pathname, searchParams } = address(request);
  const [, what, id] = pathname.split('/');
  const answer = (status: number, body: object) => response.writeHead(status).end(JSON.stringify(body));
  if (!allowed(request))
    return answer(403, { error: 'refused' });
  if (what === 'browsers')
    return answer(200, [...browsers.values()].map(({ id, since }) => ({ id, since })));
  const browser = browsers.get(id);
  if (what === 'quiet' && browser) {
    browser.quietUntil = Date.now() + Number(searchParams.get('ms'));
    return answer(200, {});
  }
  if (what !== 'ask' || !browser)
    return answer(404, { error: `no ${pathname}` });
  const asked = request.toArray().then(chunks => browser.ask(JSON.parse(Buffer.concat(chunks).toString())));
  await asked.then(result => answer(200, result), error => answer(500, { error: error.message }));
});

const sockets = new WebSocketServer({ noServer: true, maxPayload: 256 * 1024 * 1024 }); // Playwright's own limit
server.on('upgrade', (request, socket, head) => {
  socket.on('error', () => {}); // a client that leaves before its 403
  const { pathname } = address(request);
  const [, what, id] = pathname.split('/');
  const origin = what === 'cdp' ? undefined : `chrome-extension://${ID}`;
  const known = what === 'control' || (what === 'session' && waiting.has(pathname)) || (what === 'cdp' && browsers.has(id));
  if (!known || !allowed(request, origin))
    return socket.end('HTTP/1.1 403 Forbidden\r\n\r\n');
  sockets.handleUpgrade(request, socket, head, end => {
    end.on('error', () => {}); // or one message over maxPayload ends the relay, and every session with it
    if (what === 'control')
      control(end);
    else if (what === 'session')
      pipe(waiting.get(pathname)!, end);
    else
      void startSession(end, browsers.get(id)!);
  });
});
server.listen(Number(port), '127.0.0.1', () => console.log(`relay on ${ADDRESS}, for extension ${ID}`)); // and for this one
