import { NavLink, Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useEffect } from "react";
import { useApp } from "../state/store.jsx";
import { useAuth } from "../state/auth.jsx";
import { nav, roles, home, screens } from "../data/screens.js";
import { href } from "../lib/links.js";
import { Icon, Logo } from "./ui.jsx";
import Dialog from "./Dialog.jsx";

const AUTH = ["/sign-in", "/enroll", "/workspace", "/session"];
const PUB_NAV = [
  ["P01", "Shortages", "volunteer_activism"],
  ["P04", "Statistics", "bar_chart"],
  ["P03", "My Pledges", "receipt_long"],
  ["A01", "Sign in", "login"],
];

function NavItem({ id, label, icon }) {
  return (
    <NavLink to={href(id)} end className={({ isActive }) => `navlink ${isActive ? "active" : ""}`}>
      <Icon name={icon} />
      {label}
    </NavLink>
  );
}

export default function Shell() {
  const { role, drawer, setDrawer, ctx, setCtx, toast, setRole, setFixtureAuthed, fixtureWorkspaces, tip } = useApp();
  const auth = useAuth();
  const loc = useLocation();
  const go = useNavigate();
  const pub = role === "pub";
  const authPage = AUTH.includes(loc.pathname);
  const items = pub ? [] : nav[role] || [];
  const drawerItems = pub ? PUB_NAV : items;
  const liveSession = auth.live && !!auth.session;
  const workspaceList = liveSession ? auth.workspaces : fixtureWorkspaces;
  const currentWorkspace = workspaceList[+ctx] || workspaceList[0];

  useEffect(() => { setDrawer(false); window.scrollTo(0, 0); }, [loc.pathname, setDrawer]);
  useEffect(() => {
    if (!drawer) return;
    const k = (e) => e.key === "Escape" && setDrawer(false);
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [drawer, setDrawer]);

  const handleWorkspaceChange = (e) => {
    const idx = e.target.value;
    setCtx(idx);
    const chosen = workspaceList[+idx];
    if (chosen) {
      setRole(chosen.ui_role);
      go(href(home[chosen.ui_role]));
    }
  };

  const signOut = async () => {
    if (liveSession) {
      await auth.logout();
      auth.setExpired(false);
      go(href("A04"), { state: { mode: "signed_out" } });
      tip("Signed out successfully");
      return;
    }
    setFixtureAuthed(false);
    setRole("pub");
    setCtx("0");
    go(href("A04"), { state: { mode: "signed_out" } });
    tip("Signed out successfully");
  };

  // A 401 from any API call ends the session cleanly.
  useEffect(() => {
    if (auth.expired) {
      auth.setExpired(false);
      go(href("A04"), { state: { mode: "expired" } });
      tip("Your session expired. Please sign in again.");
    }
  }, [auth.expired]); // eslint-disable-line react-hooks/exhaustive-deps

  const cur = screens.find((s) => s.rt === loc.pathname);
  const activeWsLabel = currentWorkspace
    ? `${currentWorkspace.org_name} · ${currentWorkspace.region_name}${currentWorkspace.readOnly ? " (Read-only)" : ""}`
    : roles[role] || "Operations";

  return (
    <>
      <a href="#main" className="sr">Skip to main content</a>
      <div className="frame">
        {!authPage && (
          <aside className="side">
            <div className="brand">
              <Link to={href(home[role])} aria-label="GAITH"><Logo width={140} /></Link>
            </div>
            {!pub && (
              <div className="ctx">
                <div className="ctxhead">
                  <label htmlFor="ctx">Workspace</label>
                  {workspaceList.length > 1 && <Link to={href("A03")} className="ctxswitch">Switch</Link>}
                </div>
                <select id="ctx" value={String(workspaceList[+ctx] ? +ctx : 0)} onChange={handleWorkspaceChange}>
                  {workspaceList.map((w, i) => (
                    <option key={w.key} value={String(i)}>
                      {w.org_name} · {w.region_name} ({w.role_label})
                    </option>
                  ))}
                </select>
              </div>
            )}
            <nav aria-label="Main navigation">
              {(pub ? PUB_NAV.slice(0, 3) : items).map(([id, l, ic]) => <NavItem key={id} id={id} label={l} icon={ic} />)}
            </nav>
            <div className="foot">
              {pub ? (
                <Link to={href("A01")} className="side-signin">
                  <Icon name="login" size="sm" />
                  Sign in
                </Link>
              ) : (
                <>
                  <span>{liveSession && auth.user ? auth.user.full_name : roles[role]}</span>
                  <button type="button" onClick={signOut}>Sign out</button>
                </>
              )}
            </div>
          </aside>
        )}
        <div className="main-col">
          {!authPage && (
            <header className={`topbar ${pub ? "public" : "staff"}`}>
              <button
                type="button"
                className="icon-btn"
                aria-label="Menu"
                aria-expanded={drawer}
                onClick={() => setDrawer(!drawer)}
              >
                <Icon name="menu" size="lg" />
              </button>
              <Link to={href(home[role])} aria-label="GAITH"><Logo width={96} /></Link>
              <span className="spacer" />
              {pub && (
                <Link to={href("A01")} className="btn primary" style={{ minHeight: 38, borderRadius: 10, padding: "0 14px" }}>
                  Sign in
                </Link>
              )}
            </header>
          )}
          {drawer && (
            <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && setDrawer(false)}>
              <div className="drawer" role="dialog" aria-modal="true" aria-label="Menu">
                <div className="head">
                  Menu
                  <button type="button" className="icon-btn" aria-label="Close" onClick={() => setDrawer(false)}>
                    <Icon name="close" />
                  </button>
                </div>
                {!pub && (
                  <div style={{ padding: "4px 8px 10px" }}>
                    <select
                      aria-label="Workspace"
                      className="select"
                      style={{ minHeight: 40, fontSize: 13 }}
                      value={String(workspaceList[+ctx] ? +ctx : 0)}
                      onChange={handleWorkspaceChange}
                    >
                      {workspaceList.map((w, i) => (
                        <option key={w.key} value={String(i)}>
                          {w.org_name} · {w.region_name}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
                <div className="drawer-list">
                  {drawerItems.map(([id, l, ic]) => <NavItem key={id} id={id} label={l} icon={ic} />)}
                </div>
                {!pub && (
                  <div style={{ marginTop: "auto", padding: "12px 8px", borderTop: "1px solid var(--line)" }}>
                    <button type="button" className="btn block" onClick={signOut}>Sign out</button>
                  </div>
                )}
              </div>
            </div>
          )}
          {!pub && !authPage && (
            <div className="ctxbar only-desk">
              <span>{activeWsLabel}</span>
              <span className="fresh">
                <Icon name="schedule" size="sm" />
                {liveSession ? "Connected to live backend · timestamps per record" : "Sample coordination dataset · Operations view"}
              </span>
            </div>
          )}
          <main id="main" tabIndex={-1} data-screen={cur?.id}>
            <div className="page-wrap"><Outlet /></div>
          </main>
          {pub && (
            <footer className="pubfoot">
              GAITH · Humanitarian Relief Coordination Platform. No private or household data is published here. For urgent life-safety emergencies, use the Android offline app or contact local emergency services.
            </footer>
          )}
        </div>
      </div>
      <Dialog />
      {toast && <div className="toast" role="status">{toast}</div>}
    </>
  );
}
