// save(state) sends the page's whole state to the server: one request at a time and only the newest state, so the last
// one the server gets is the page's last, however fast an agent types.
let waiting = null, sending = false;
async function save(state) {
  waiting = state;
  if (sending) return;
  sending = true;
  while (waiting) {
    const body = JSON.stringify(waiting);
    waiting = null;
    await fetch("state", { method: "POST", body });
  }
  sending = false;
}
