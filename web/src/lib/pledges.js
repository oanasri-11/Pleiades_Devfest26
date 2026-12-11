// A donor's pledge capability tokens live only on this device (localStorage), never in a URL.
// The token is sent in the JSON body of /public/pledges/{id}/status and /cancel.
const KEY = "gaith.pledges";
export const savedPledges = () => { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch { return []; } };
export function savePledge(p) {
  try { localStorage.setItem(KEY, JSON.stringify([p, ...savedPledges().filter((x) => x.id !== p.id)].slice(0, 20))); } catch { /* private mode: the pledge still exists, but cannot be looked up later */ }
}
