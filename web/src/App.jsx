import { Navigate, Route, Routes } from "react-router-dom";
import { screens, home, PUBLIC_IDS } from "./data/screens.js";
import { useApp } from "./state/store.jsx";
import { useAuth } from "./state/auth.jsx";
import Shell from "./components/Shell.jsx";
import { Banner, Blocked, Skeleton } from "./components/ui.jsx";
import { PublicHome, Pledge, PledgeStatus } from "./pages/Public.jsx";
import { LiveHome, LivePledge, LiveStatus } from "./pages/PublicLive.jsx";
import { LIVE } from "./api/client.js";
import { TablePage, DetailPage, FormPage, DashPage, ScopesPage } from "./pages/Generic.jsx";
import { IndexPage, WalkPage } from "./pages/Meta.jsx";
import { href } from "./lib/links.js";

const BANNERS = {
  offline: ["offline", "cloud_off", "تعذّر الاتصال. آخر تحديث ناجح 14:15. تُعرض آخر بيانات محمّلة، والإجراءات التي تحتاج الخادم معطّلة."],
  conflict: ["warn", "sync_problem", "قد يكون السجل تغيّر منذ فتحته. أي تعديل سيُرفض بخطأ STALE_VERSION حتى تحدّث الصفحة."],
  error: ["err", "error", "تعذّر الاتصال بالخادم أثناء التحميل. حاول مجدداً. لا تُفقد أي بيانات أدخلتها."],
};

function Screen({ cfg }) {
  const { role, ps } = useApp();
  const auth = useAuth();
  const t = cfg.type;
  if (auth.live && auth.session && !auth.ready) return <Skeleton />;
  // Staff routes need a role. The role selector is prototype scaffolding, not authentication.
  if (role === "pub" && !PUBLIC_IDS.includes(cfg.id) && cfg.role !== "pub" && !(cfg.role === "all" && (!auth.live || auth.session)))
    return <Blocked icon="lock" title="تسجيل الدخول مطلوب" body="هذه الصفحة لفريق العمل. سجّل الدخول أو اختر الدور من أداة العرض." action={{ to: href("A01"), label: "دخول الفريق" }} />;
  if (ps === "forbidden" && cfg.role !== "pub" && cfg.role !== "all")
    return <Blocked icon="block" title="لا تملك صلاحية هذه الصفحة" body="لا يتضمن دورك أو نطاقك هذه العملية. إن كنت ترى أن هذا خطأ، تواصل مع مسؤول منظمتك. لا نكشف وجود السجل." action={{ to: href(home[role]), label: "العودة إلى الصفحة الرئيسية" }} />;
  if (ps === "loading" && !["home", "pledge", "pledgestatus"].includes(t)) return <Skeleton />;
  const b = BANNERS[ps];
  const banner = b && !["home", "pledgestatus", "form"].includes(t) ? <Banner tone={b[0]} icon={b[1]}>{b[2]}</Banner> : null;
  const body = {
    home: LIVE ? <LiveHome /> : <PublicHome />, pledge: LIVE ? <LivePledge /> : <Pledge />, pledgestatus: LIVE ? <LiveStatus /> : <PledgeStatus />, scopes: <ScopesPage />, dash: <DashPage cfg={cfg} />, table: <TablePage cfg={cfg} />,
    form: <FormPage cfg={cfg} />, index: <IndexPage />, walk: <WalkPage />,
  }[t] || <DetailPage cfg={cfg} />;
  return <>{banner}{body}</>;
}

export default function App() {
  return (
    <Routes>
      <Route element={<Shell />}>
        {screens.map((s) => <Route key={s.id} path={s.rt} element={<Screen cfg={s} />} />)}
        <Route path="/offers/:ref" element={<Screen cfg={screens[1]} />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
