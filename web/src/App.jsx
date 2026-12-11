import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { screens, home, PUBLIC_IDS } from "./data/screens.js";
import { useApp } from "./state/store.jsx";
import { useAuth } from "./state/auth.jsx";
import Shell from "./components/Shell.jsx";
import { Blocked, Btn, Skeleton } from "./components/ui.jsx";
import { PublicHome, Pledge, PledgeStatus } from "./pages/Public.jsx";
import { LiveHome, LivePledge, LiveStatus } from "./pages/PublicLive.jsx";
import { LIVE } from "./api/client.js";
import { TablePage, DetailPage, FormPage, DashPage, ScopesPage } from "./pages/Generic.jsx";
import { href } from "./lib/links.js";

function SessionOutcomePage() {
  const { state } = useLocation();
  const mode = state?.mode || "signed_out";
  const cards = {
    expired: {
      icon: "schedule",
      title: "Session expired",
      body: "Your authentication session expired or was revoked. Please sign in again to continue.",
      to: "A01",
      label: "Sign in",
    },
    forbidden: {
      icon: "block",
      title: "Access restricted",
      body: "Your active role or scope grant does not authorize this page. Contact your organization administrator.",
      to: "A03",
      label: "Choose workspace",
    },
    signed_out: {
      icon: "logout",
      title: "Signed out",
      body: "Your session has been ended and authentication credentials cleared.",
      to: "P01",
      label: "Back to shortages",
    },
  };
  const c = cards[mode] || cards.signed_out;
  return (
    <div className="narrow" style={{ paddingTop: 24 }}>
      <Blocked icon={c.icon} title={c.title} body={c.body} action={{ to: href(c.to), label: c.label }} />
      {mode === "signed_out" && (
        <div style={{ marginTop: 12, textAlign: "center" }}>
          <Btn kind="primary" to={href("A01")}>Sign in</Btn>
        </div>
      )}
    </div>
  );
}

function Screen({ cfg }) {
  const { role } = useApp();
  const auth = useAuth();
  const t = cfg.type;
  if (auth.live && auth.session && !auth.ready) return <Skeleton />;

  const isPublic = PUBLIC_IDS.includes(cfg.id) || cfg.role === "pub";
  if (auth.live && !auth.session && !isPublic) {
    return (
      <Blocked
        icon="lock"
        title="Sign in required"
        body="Please sign in to access this workspace."
        action={{ to: href("A01"), label: "Sign in" }}
      />
    );
  }
  if (!auth.live && role === "pub" && !isPublic && cfg.role !== "all") {
    return (
      <Blocked
        icon="lock"
        title="Sign in required"
        body="Please sign in to access this workspace."
        action={{ to: href("A01"), label: "Sign in" }}
      />
    );
  }
  if (cfg.role === "adm" && role !== "adm" && (!auth.live || !auth.admin)) {
    return (
      <Blocked
        icon="block"
        title="Administrator access required"
        body="Platform administrator privileges are separate from organization memberships."
        action={{ to: href(home[role] || "P01"), label: "Return to workspace" }}
      />
    );
  }

  return (
    {
      home: LIVE ? <LiveHome /> : <PublicHome />,
      pledge: LIVE ? <LivePledge /> : <Pledge />,
      pledgestatus: LIVE ? <LiveStatus /> : <PledgeStatus />,
      scopes: <ScopesPage />,
      dash: <DashPage cfg={cfg} />,
      table: <TablePage cfg={cfg} />,
      form: <FormPage cfg={cfg} />,
      session: <SessionOutcomePage />,
    }[t] || <DetailPage cfg={cfg} />
  );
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
