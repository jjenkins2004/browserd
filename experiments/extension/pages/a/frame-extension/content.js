// Stands in for a password manager: puts a frame of its own, in a closed shadow root, in a page that sends `put-frame`.
// As Bitwarden's does, it guards it: a changed address is set back, and a frame taken out is put in again.

const FRAME = chrome.runtime.getURL('frame.html');
addEventListener('frame-extension', () => document.documentElement.dataset.frameExtension = FRAME);

addEventListener('put-frame', () => {
  const host = document.createElement('div');
  const shadow = host.attachShadow({ mode: 'closed' });
  const put = () => {
    const frame = document.createElement('iframe');
    frame.src = FRAME;
    new MutationObserver(() => frame.src === FRAME || (frame.src = FRAME)).observe(frame, { attributes: true });
    shadow.replaceChildren(frame);
    document.body.append(host);
  };
  put();
  setInterval(() => host.isConnected && shadow.querySelector('iframe') || put(), 100);
});
