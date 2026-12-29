// Shared by every page. A page calls mark() when the action's effect has finished (its last DOM change, the end of
// its animation), and may mark steps before it only as "The final change marks last" allows (experiments/wait/README.md at
// fb7e328). The runner reads window.__waitDone afterwards: a plain global no rule looks at, never a request or a DOM
// change. ready() tells the runner the page is set up and the action may start.
//
// Modifiers any page takes as query parameters, none of which ever stop or set the mark:
// - noise=1: an ad that rotates, a video-like player, a carousel and a countdown, from before the action.
// - poll=1: a fetch every second and a websocket pushing messages, from before the action.
// - churn=<kinds>: noise that starts as from says: ready (when the page calls ready(), before the action), action
//   (the default: the first trusted click or key press after ready(), so a rule cannot tell it from the effect by
//   its having been there before) or load (when the page loads, for a page a navigation goes to). The kinds are
//   CHURN's keys; tick<ms>, text that changes every ms ms; and cells<n>x<ms>, a table of n cells each changing every
//   ms ms from its own random offset, so the page changes every few ms though no one cell changes fast (a live price
//   table, sports scores). framead needs adframe, the other site's origin.
const P = new URLSearchParams(location.search);
const num = (key, fallback) => (P.has(key) ? Number(P.get(key)) : fallback);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const $ = (id) => document.getElementById(id);

function mark() {
  window.__waitDone = Date.now();
}

function ready() {
  window.__waitReady = true;
  if (P.has('churn') && P.get('from') === 'ready') startChurn();
}

async function getJson(path) {
  const res = await fetch(path, { cache: 'no-store' });
  return res.json();
}

// Runs a render as the page's `render` parameter says: now when it is absent, after the next frame (frame), or after a
// timer of the given ms.
function renderLater(mode, fn) {
  if (mode === 'frame') requestAnimationFrame(fn);
  else if (mode) setTimeout(fn, Number(mode));
  else fn();
}

function list(el, items) {
  el.replaceChildren(...items.map((text) => Object.assign(document.createElement('li'), { textContent: text })));
}

function noise() {
  const box = document.createElement('aside');
  box.innerHTML = `
    <style>
      #carousel div { position: absolute; opacity: 0; transition: opacity 400ms; }
      #carousel div.on { opacity: 1; }
      #bar { height: 4px; background: #c00; width: 0; }
    </style>
    <div id="ad"><img alt="" width="1" height="1"><span>Ad</span></div>
    <div id="player"><canvas width="80" height="45"></canvas><div id="bar"></div><span id="clock">0:00</span></div>
    <div id="carousel" style="position: relative; height: 1.5em"><div class="on">Slide 1</div><div>Slide 2</div><div>Slide 3</div></div>
    <div>Sale ends in <span id="countdown">10:00:00</span></div>`;
  document.body.append(box);
  const ads = ['Buy shoes', 'Cheap flights', 'New phone', 'Car insurance'];
  let ad = 0;
  setInterval(() => {
    ad = (ad + 1) % ads.length;
    box.querySelector('#ad span').textContent = ads[ad];
    box.querySelector('#ad img').src = `/img?ms=50&v=${Date.now()}`;
  }, 1500);
  const ctx = box.querySelector('canvas').getContext('2d');
  (function frame(t) {
    ctx.fillStyle = `hsl(${(t / 10) % 360} 60% 50%)`;
    ctx.fillRect(0, 0, 80, 45);
    requestAnimationFrame(frame);
  })(0);
  const began = Date.now();
  setInterval(() => {
    const s = Math.floor((Date.now() - began) / 1000);
    box.querySelector('#bar').style.width = `${(Date.now() - began) / 100 % 100}%`;
    box.querySelector('#clock').textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  }, 250);
  const slides = box.querySelectorAll('#carousel div');
  let slide = 0;
  setInterval(() => {
    slides[slide].classList.remove('on');
    slide = (slide + 1) % slides.length;
    slides[slide].classList.add('on');
  }, 2000);
  let left = 36000;
  setInterval(() => {
    left--;
    box.querySelector('#countdown').textContent =
      [left / 3600, (left / 60) % 60, left % 60].map((n) => String(Math.floor(n)).padStart(2, '0')).join(':');
  }, 1000);
}

// A fetch at once and then every second, each showing when it was answered.
function poll(box) {
  const el = box.appendChild(document.createElement('p'));
  const once = async () => {
    const { t } = await getJson('/api/poll');
    el.textContent = `Updated ${new Date(t).toLocaleTimeString()}`;
  };
  once();
  setInterval(once, 1000);
}

function socket(box) {
  const el = box.appendChild(document.createElement('p'));
  let pushed = 0;
  new WebSocket(`ws://${location.host}/ws`).onmessage = () => { el.textContent = `${++pushed} new messages`; };
}

function polling() {
  const box = document.body.appendChild(document.createElement('aside'));
  poll(box);
  socket(box);
}

function carousel(box, every) {
  const el = box.appendChild(document.createElement('div'));
  el.className = 'carousel';
  el.innerHTML = '<style>.carousel div { opacity: 0; transition: opacity 300ms } .carousel div.on { opacity: 1 }</style>' +
    '<div class="on">Slide 1</div><div>Slide 2</div><div>Slide 3</div>';
  const slides = el.querySelectorAll('div');
  let i = 0;
  setInterval(() => {
    slides[i].classList.remove('on');
    i = (i + 1) % slides.length;
    slides[i].classList.add('on');
  }, every);
}

// An ad shown at once, then a new one (text and image) every `every` ms.
function ad(box, every) {
  const el = box.appendChild(document.createElement('div'));
  el.innerHTML = '<img alt="" width="1" height="1"><span></span>';
  const ads = ['Buy shoes', 'Cheap flights', 'New phone', 'Car insurance'];
  let i = 0;
  const show = () => {
    el.querySelector('span').textContent = ads[i++ % ads.length];
    el.querySelector('img').src = `/img?ms=50&v=${Date.now()}`;
  };
  show();
  setInterval(show, every);
}

// A price that changes every `every` ms, or every 16-30 ms (a ticker, or a video's frames) when every is 0.
function tick(box, every) {
  const el = box.appendChild(document.createElement('div'));
  let price = 100;
  (function step() {
    price += Math.random() - 0.5;
    el.textContent = `ACME ${price.toFixed(2)}`;
    setTimeout(step, every || 16 + Math.random() * 14);
  })();
}

// n cells, each changing every `every` ms, starting at a random offset within the first period.
function cells(box, n, every) {
  const table = box.appendChild(document.createElement('table'));
  const row = table.insertRow();
  for (let i = 0; i < n; i++) {
    const cell = row.insertCell();
    let value = 100 + i;
    const update = () => { value += Math.random() - 0.5; cell.textContent = value.toFixed(2); };
    update();
    setTimeout(() => { update(); setInterval(update, every); }, Math.random() * every);
  }
}

// A request the server holds 30 s, made again each time it is answered.
async function longpoll() {
  for (;;) await fetch('/api/longpoll?ms=30000', { cache: 'no-store' }).catch(() => sleep(1000));
}

const CHURN = {
  carousel500: (box) => carousel(box, 500),
  carousel3000: (box) => carousel(box, 3000),
  ad3000: (box) => ad(box, 3000),
  ticker: (box) => tick(box, 0),
  framead: (box) => box.append(Object.assign(document.createElement('iframe'), { src: `${P.get('adframe')}/pages/ad.html?every=1000` })),
  poll,
  longpoll,
  socket,
};

// The churn goes in the page's [data-noise-box] if it has one (anim.html's modal), else at the end of the body.
function startChurn() {
  const box = document.querySelector('[data-noise-box]') ?? document.body.appendChild(document.createElement('aside'));
  for (const kind of P.get('churn').split(',')) {
    const grid = kind.match(/^cells(\d+)x(\d+)$/);
    if (grid) cells(box, Number(grid[1]), Number(grid[2]));
    else if (kind.startsWith('tick')) tick(box, Number(kind.slice(4)));
    else CHURN[kind](box);
  }
}

addEventListener('DOMContentLoaded', () => {
  if (P.get('noise') === '1') noise();
  if (P.get('poll') === '1') polling();
});
if (P.has('churn') && P.get('from') === 'load') addEventListener('load', startChurn);
if (P.has('churn') && (P.get('from') ?? 'action') === 'action') {
  let started = false;
  const onAction = (e) => {
    if (!e.isTrusted || !window.__waitReady || started) return;
    started = true;
    startChurn();
  };
  document.addEventListener('pointerdown', onAction, true);
  document.addEventListener('keydown', onAction, true);
}
