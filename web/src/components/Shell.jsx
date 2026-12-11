import { NavLink, Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useEffect } from "react";
import { useApp } from "../state/store.jsx";
import { useAuth } from "../state/auth.jsx";
import { nav, roles, home, screens } from "../data/screens.js";
import { href } from "../lib/links.js";
import { Icon, Logo } from "./ui.jsx";
import Dialog from "./Dialog.jsx";
import ProtoBar, { Handoff } from "./ProtoBar.jsx";

const AUTH = ["/sign-in", "/enroll", "/workspace", "/session"];
const PUB_NAV = [["P01", "النواقص المؤكدة", "volunteer_activism"], ["P04", "الملخّص العام", "bar_chart"], ["P03", "تعهداتي", "receipt_long"], ["A01", "دخول الفريق", "badge"]];

function NavItem({ id, label, icon }) {
  return <NavLink to={href(id)} end className={({ isActive }) => `navlink ${isActive ? "active" : ""}`}><Icon name={icon} />{label}</NavLink>;
}

export default function Shell() {
  const { role, drawer, setDrawer, viewport, ctx, setCtx, toast, setRole, tip } = useApp();
  const auth = useAuth();
  const loc = useLocation();
  const go = useNavigate();
  const pub = role === "pub";
  const authPage = AUTH.includes(loc.pathname);
  const items = pub ? [] : nav[role] || [];
  const drawerItems = pub ? PUB_NAV : items;
  const liveSession = auth.live && !!auth.session;
  const ctxOpts = liveSession
    ? (auth.memberships.length ? auth.memberships.map((m) => `${m.org_name} · ${m.region_name}`) : ["كل المنظمات"])
    : role === "aso" || role === "crd" ? ["جمعية الأمل · الجزائر العاصمة", "جمعية الأمل · وهران"] : ["جمعية الأمل · الجزائر العاصمة"];

  useEffect(() => { setDrawer(false); window.scrollTo(0, 0); }, [loc.pathname, setDrawer]);
  useEffect(() => {
    if (!drawer) return;
    const k = (e) => e.key === "Escape" && setDrawer(false);
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [drawer, setDrawer]);

  const signOut = async () => {
    if (liveSession) { await auth.logout(); auth.setExpired(false); go(href("A04")); return tip("أُنهيت الجلسة"); }
    setRole("pub"); go(href("A04")); tip("أُنهيت الجلسة (عرض تجريبي)");
  };
  // A 401 from any call ends the session. Show the session-expired screen once instead of a broken page.
  useEffect(() => { if (auth.expired) { auth.setExpired(false); go(href("A04")); tip("انتهت جلستك. سجّل الدخول للمتابعة."); } }, [auth.expired]); // eslint-disable-line react-hooks/exhaustive-deps
  const cur = screens.find((s) => s.rt === loc.pathname);

  return (
    <>
      <a href="#main" className="sr">انتقل إلى المحتوى</a>
      <ProtoBar />
      <div className={`frame ${viewport !== "auto" ? "sized" : ""}`} style={viewport !== "auto" ? { width: `${viewport}px`, maxWidth: "100%" } : undefined}>
        {!pub && !authPage && (
          <aside className="side">
            <div className="brand"><Link to={href(home[role])} aria-label="غيث"><Logo width={140} /></Link></div>
            <div className="ctx">
              <label htmlFor="ctx">مساحة العمل</label>
              <select id="ctx" value={ctx} onChange={(e) => setCtx(e.target.value)}>{ctxOpts.map((o, i) => <option key={o} value={i}>{o}</option>)}</select>
            </div>
            <nav aria-label="القائمة الرئيسية">{items.map(([id, l, ic]) => <NavItem key={id} id={id} label={l} icon={ic} />)}</nav>
            <div className="foot"><span>{liveSession && auth.user ? auth.user.full_name : roles[role]}</span><button type="button" onClick={signOut}>خروج</button></div>
          </aside>
        )}
        <div className="main-col">
          <header className={`topbar ${pub ? "public" : "staff"}`}>
            <button type="button" className="icon-btn" aria-label="القائمة" aria-expanded={drawer} onClick={() => setDrawer(!drawer)}><Icon name="menu" size="lg" /></button>
            <Link to={href(home[role])} aria-label="غيث"><Logo width={84} /></Link>
            <span className="spacer" />
            {pub && (
              <nav className="pub-wide flex" style={{ gap: 4 }} aria-label="التنقل العام">
                {PUB_NAV.slice(0, 3).map(([id, l]) => <NavLink key={id} to={href(id)} end className={({ isActive }) => `toplink ${isActive ? "active" : ""}`}>{l}</NavLink>)}
              </nav>
            )}
            {pub && <Link to={href("A01")} className="btn primary pub-wide" style={{ minHeight: 40, borderRadius: 12 }}>دخول الفريق</Link>}
          </header>
          {drawer && (
            <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && setDrawer(false)}>
              <div className="drawer" role="dialog" aria-modal="true" aria-label="القائمة">
                <div className="head">القائمة<button type="button" className="icon-btn" aria-label="إغلاق" onClick={() => setDrawer(false)}><Icon name="close" /></button></div>
                <div className="drawer-list">{drawerItems.map(([id, l, ic]) => <NavItem key={id} id={id} label={l} icon={ic} />)}</div>
              </div>
            </div>
          )}
          {!pub && !authPage && (
            <div className="ctxbar only-desk"><span>{ctxOpts[+ctx] || ctxOpts[0]}</span><span className="fresh"><Icon name="schedule" size="sm" />{liveSession ? "متصل بالخادم · الوقت عند كل قائمة" : "آخر تحديث 14:15"}</span></div>
          )}
          <main id="main" tabIndex={-1} data-screen={cur?.id}><Outlet /></main>
          {pub && <footer className="pubfoot">غيث · منصة التنسيق الإغاثي. لا تُعرض هنا أي بيانات خاصة. لطلب المساعدة العاجلة استخدم تطبيق أندرويد أو اتصل برقم الطوارئ المحلي.</footer>}
        </div>
      </div>
      <Dialog />
      {toast && <div className="toast" role="status">{toast}</div>}
      <Handoff screen={cur} />
    </>
  );
}
