import { useNavigate } from "react-router-dom";
import { useApp } from "../state/store.jsx";
import { useAuth } from "../state/auth.jsx";
import { roles, home } from "../data/screens.js";
import { href } from "../lib/links.js";
import { Icon } from "./ui.jsx";

const PS = [["ok", "عادية"], ["loading", "تحميل"], ["empty", "فارغة"], ["error", "خطأ API"], ["forbidden", "ممنوع"], ["offline", "غير متصل"], ["conflict", "تعارض إصدار"]];
const VP = [["auto", "تلقائي"], ["1440", "1440"], ["768", "768"], ["390", "390"]];

// Review scaffolding only. It is not authentication and is not part of the product navigation.
export default function ProtoBar() {
  const { role, setRole, ps, setPs, viewport, setViewport, hand, setHand } = useApp();
  const nav = useNavigate();
  const auth = useAuth();
  const real = auth.live && !!auth.session;
  const sel = (label, value, set, opts) => (
    <label>{label}<select value={value} onChange={(e) => set(e.target.value)}>{opts.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
  );
  return (
    <div className="proto" role="region" aria-label="أداة العرض">
      <b>أداة العرض · ليست جزءاً من المنتج</b>
      {real ? <span>جلسة حقيقية · الدور من العضوية</span> : sel("الدور", role, (r) => { setRole(r); nav(href(home[r])); }, Object.entries(roles))}
      {sel("حالة الصفحة", ps, setPs, PS)}
      {sel("العرض", viewport, setViewport, VP)}
      <span className="spacer" />
      <button type="button" onClick={() => nav(href("M01"))}>فهرس الشاشات</button>
      <button type="button" onClick={() => nav(href("M02"))}>السيناريوهان</button>
      <button type="button" className={hand ? "on" : ""} aria-pressed={hand} onClick={() => setHand(!hand)}>ملاحظات التسليم</button>
    </div>
  );
}

const CT = { ok: "مرتبط بمسار", plan: "تكامل مخطّط", gap: "فجوة خلفية" };
export function Handoff({ screen }) {
  const { hand, setHand } = useApp();
  if (!hand || !screen) return null;
  const h = screen.h && screen.h !== "—" ? screen.h.split(" | ") : [];
  const rows = [
    ["الدور والنطاق", roles[screen.role] || "كل الأدوار", "auto"],
    ["المسار في المتصفح", screen.rt, "ltr"],
    ["المرحلة وحالة العقد", `${screen.ph === "MVP" ? "MVP" : "لاحقاً"} · ${CT[screen.c]}`, "auto"],
    ["الكيان", h[0] || "—", "ltr"], ["الطريقة والمسار", h[1] || "—", "ltr"], ["الطلب والاستجابة", h[2] || "—", "ltr"],
    ["التحقق", h[3] || "—", "auto"], ["الصلاحيات", h[4] || "—", "auto"],
    ["إجراءات واجهة فقط", "التصفية، فتح الدرج، التنقل بين الخطوات، تبديل حالات العرض.", "auto"],
  ];
  return (
    <aside className="handoff" aria-label="ملاحظات التسليم">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <b>ملاحظات التسليم</b>
        <button type="button" className="icon-btn" aria-label="إغلاق" onClick={() => setHand(false)}><Icon name="close" /></button>
      </div>
      <div style={{ marginTop: 8, font: "600 15px/24px var(--font)" }}><bdi dir="ltr" className="mono" style={{ fontSize: 13 }}>{screen.id}</bdi> · {screen.t}</div>
      {rows.map(([k, v, d]) => <div className="hrow" key={k}><div className="k">{k}</div><bdi dir={d}>{v}</bdi></div>)}
    </aside>
  );
}
