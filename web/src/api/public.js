// Public (anonymous) donor API. Set VITE_USE_API=1 to call the FastAPI backend through the dev proxy;
// otherwise synthetic fixtures are used. /public/offers returns IDs without item or collection-point labels,
// so labels always come from fixtures until a safe public projection exists (gap register).
import { api, LIVE } from "./client.js";

export { LIVE };
const pub = (path, opts) => api(path, { ...opts, auth: false });

export const getStatistics = () => pub("/public/statistics");
export const getOffers = (query) => pub("/public/offers", { query });
export const createPledge = (p) => pub("/public/pledges", { method: "POST", body: p });
export const pledgeStatus = (id, management_token) => pub(`/public/pledges/${id}/status`, { method: "POST", body: { management_token } });
export const cancelPledge = (id, management_token) => pub(`/public/pledges/${id}/cancel`, { method: "POST", body: { management_token } });
