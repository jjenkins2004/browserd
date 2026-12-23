// The recorder's script, run in an isolated world of its own in every frame (recorder.py): the page's own scripts never
// see it, and it touches nothing of theirs. It logs every change to an element into a ring, each marked by whether it
// shows on the page, and each CSS animation or transition that starts, for read to hand over. It keeps no text and no
// attribute value, only names and times.
(() => {
  if (globalThis.browserdRecorder) return;
  // Changes a ring holds; a heavy page's first parse logs about two per element.
  const RING = window === window.top ? 32768 : 4096;
  const ANIMATIONS_MOST = 256;
  const NAMES_MOST = 256;  // attribute names a ring tells apart; later ones share OTHER's
  const VISIBILITY_MOST = 32;
  // An event's kind: one of these, or ATTRIBUTE plus the attribute name's place in names; UNSHOWN more if the change
  // shows nothing on the page.
  const ADDED = 0, REMOVED = 1, CHILDREN = 2, TEXT = 3, STYLE = 4, ATTRIBUTE = 5, UNSHOWN = 1 << 16;
  // A change shows on the page if it changes a drawn element (one with a box, not display:none or visibility:hidden, or
  // one held finds drawn by what holds it; anywhere on the page, scrolled to or not): text in it, an element added to
  // it or taken from it that is not one of UNDRAWN (added, it must be drawn too), or an attribute SHOWING names or an
  // aria-* one, on it or on a child of it that is not one of UNDRAWN, as a change that hides an element leaves it
  // undrawn by the time it is read. The rest, such as script tags an ad adds and takes away or data-* attributes, is
  // the page's plumbing.
  const UNDRAWN = new Set(['script', 'style', 'link', 'meta', 'noscript', 'template', 'base']);
  // Attributes that can change what is drawn, or what an accessibility snapshot shows, besides aria-*.
  const SHOWING = new Set(['class', 'style', 'hidden', 'src', 'srcset', 'value', 'checked', 'selected', 'disabled',
    'open', 'alt', 'title', 'placeholder', 'href', 'role', 'type', 'readonly', 'required', 'inert', 'tabindex',
    'contenteditable', 'width', 'height', 'd', 'points', 'transform', 'viewBox', 'x', 'y', 'cx', 'cy', 'r']);
  const OTHER = '(other)';
  const times = new Float64Array(RING), ids = new Int32Array(RING), kinds = new Int32Array(RING);
  let written = 0;
  const token = Math.random().toString(36).slice(2, 8);  // which document, as ids start again in each
  const numbered = new WeakMap();
  // id -> [tag, its parent's id when last added, how many elements were under it when last added or removed]
  const elements = new Map();
  let last = 0;
  const names = [], kindOf = new Map();
  const animations = [];  // [time, id, kind, duration, delay, iterations]
  const visibility = [[Date.now(), document.visibilityState]];
  const watched = new WeakSet();

  const id = (node) => {
    let found = numbered.get(node);
    if (found === undefined) {
      found = ++last;
      numbered.set(node, found);
      elements.set(found, [node.nodeType === 1 ? node.localName : node.nodeName.toLowerCase(), 0, 0]);
      if (elements.size > RING) elements.delete(elements.keys().next().value);
    }
    return found;
  };
  const log = (time, node, kind, shown) => {
    const slot = written % RING;
    times[slot] = time;
    ids[slot] = id(node);
    kinds[slot] = shown ? kind : kind + UNSHOWN;
    written++;
  };
  const attribute = (name) => {
    let kind = kindOf.get(name);
    if (kind === undefined) {
      if (names.length >= NAMES_MOST && name !== OTHER) return attribute(OTHER);
      kind = ATTRIBUTE + names.length;
      names.push(name);
      kindOf.set(name, kind);
    }
    return kind;
  };
  const host = (node) => (node instanceof ShadowRoot ? node.host : node);
  const sized = (element, parent) => {
    const entry = elements.get(id(element));
    if (!entry) return;
    if (parent) entry[1] = id(parent);
    entry[2] = element.getElementsByTagName('*').length;
  };

  const observer = new MutationObserver((records) => {
    const now = Date.now();
    const seen = new Map();  // element -> whether it is drawn, read once a call, as each read lays out the page
    const drawn = (node) => {
      if (!node) return false;
      if (node.nodeType === 9) return true;  // the document itself
      if (node.nodeType !== 1) return false;
      let found = seen.get(node);
      if (found === undefined) {
        found = node.isConnected && (node.checkVisibility({visibilityProperty: true}) || held(node));
        seen.set(node, found);
      }
      return found;
    };
    // Drawn by what holds it, though it has no box of its own: a display:contents element, or a closed select's option.
    const held = (node) => {
      if (node.localName === 'option' || node.localName === 'optgroup') return drawn(node.closest('select'));
      const style = getComputedStyle(node);
      return style.display === 'contents' && style.visibility === 'visible' && drawn(host(node.parentNode));
    };
    const content = (node) => (node.nodeType === 3 ? node.data.trim() !== ''
                                                   : node.nodeType === 1 && !UNDRAWN.has(node.localName));
    const added = (node) => content(node) && (node.nodeType === 3 || drawn(node));
    for (const record of records) {
      const target = host(record.target);
      if (record.type === 'childList') {
        log(now, target, CHILDREN,
            drawn(target) && (Array.prototype.some.call(record.addedNodes, added)
                     || Array.prototype.some.call(record.removedNodes, content)));
        for (const node of record.addedNodes) {
          if (node.nodeType !== 1) continue;
          log(now, node, ADDED, drawn(target) && added(node));
          sized(node, target);
          shadows(node);
        }
        for (const node of record.removedNodes) {
          if (node.nodeType !== 1) continue;
          log(now, node, REMOVED, drawn(target) && content(node));
          sized(node, null);
        }
      } else if (record.type === 'characterData') {
        const parent = record.target.parentNode;
        if (parent) log(now, host(parent), TEXT, record.target.nodeType === 3 && drawn(host(parent)));
      } else {
        const name = record.attributeName;
        log(now, target, name === 'style' ? STYLE : attribute(name),
            (SHOWING.has(name) || name.startsWith('aria-')) && !UNDRAWN.has(target.localName)
            && (drawn(target) || drawn(host(target.parentNode))));
        if (target.shadowRoot) watch(target.shadowRoot);  // a custom element may have attached it since it was added
      }
    }
  });
  const watch = (root) => {
    if (watched.has(root)) return;
    watched.add(root);
    observer.observe(root, {childList: true, subtree: true, attributes: true, characterData: true});
  };
  // Open shadow roots only: a closed one is out of reach, and one attached after its element was added is not seen
  // until an attribute of that element changes, or it or an ancestor is added.
  const shadows = (element) => {
    if (element.shadowRoot) watch(element.shadowRoot);
    if (!element.firstElementChild) return;
    for (const inner of element.querySelectorAll('*')) if (inner.shadowRoot) watch(inner.shadowRoot);
  };
  watch(document);
  if (document.documentElement) shadows(document.documentElement);

  const started = (event, kind, find) => {
    const element = event.target;
    if (!(element instanceof Element)) return;
    const found = event.pseudoElement ? null : element.getAnimations().find(find);
    const timing = found ? found.effect.getComputedTiming() : null;
    // A scroll-driven animation's duration is a CSSNumericValue (a percentage), not ms: sent as null, it is not
    // waited for.
    const number = (value) => (typeof value === 'number' ? value : null);
    animations.push([Date.now(), id(element), kind, timing && number(timing.duration), timing && number(timing.delay),
                     timing && (timing.iterations === Infinity ? 'Infinity' : number(timing.iterations))]);
    if (animations.length > ANIMATIONS_MOST) animations.shift();
  };
  document.addEventListener('animationstart', (event) => started(event, 'animation',
    (animation) => animation.animationName === event.animationName), true);
  document.addEventListener('transitionrun', (event) => started(event, 'transition',
    (animation) => animation.transitionProperty === event.propertyName), true);
  document.addEventListener('visibilitychange', () => {
    visibility.push([Date.now(), document.visibilityState]);
    if (visibility.length > VISIBILITY_MOST) visibility.shift();
  }, true);

  globalThis.browserdRecorder = {
    // What changed from since (ms since the epoch) on, and after change number from if known is this document's token:
    // events as flat [time, id, kind, ...] triples; next, the from that follows them; the tag, parent and size of each
    // element they name; whether the ring dropped any of them (complete: the time from which it holds every change,
    // or 0); the attribute names; the animations from since on; and the page's visibility history.
    read(since, known, from) {
      if (known !== token) from = 0;
      const events = [], named = new Set();
      const first = Math.max(0, written - RING);
      for (let at = Math.max(first, from); at < written; at++) {
        const slot = at % RING;
        if (times[slot] < since) continue;
        events.push(times[slot], ids[slot], kinds[slot]);
        named.add(ids[slot]);
      }
      const begun = animations.filter((animation) => animation[0] >= since);
      for (const animation of begun) named.add(animation[1]);
      const tags = {};
      for (const each of named) tags[each] = elements.get(each) || null;
      return {token, next: written, events, elements: tags, names, animations: begun, visibility,
              complete: first > from ? times[first % RING] : 0};
    },
  };
})();
