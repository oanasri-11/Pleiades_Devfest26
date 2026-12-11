import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useApp, stageNums } from "../state/store.jsx";
import { byId, roles, home } from "../data/screens.js";
import { href, hrefId, parseCell } from "../lib/links.js";
import DataTable from "../components/DataTable.jsx";
import { Banner, Btn, Cell, Chips, Icon, Skeleton } from "../components/ui.jsx";
import { useAuth, UI_ROLE, ORG_ROLE_AR } from "../state/auth.jsx";
import { FORMS, hasLiveForm } from "../api/forms.js";
import { isLive, isPublicTable, useLiveRows, when, lookups, hasLiveDash, useLiveDash } from "../api/live.js";
import { hasLiveDetail, useLiveDetail } from "../api/detail.js";

const TONE = { p: "primary", s: "", d: "danger" };

export const PageHead = ({ title, tag, act }) => (
  <div className="pagehead">
    <div style={{ minWidth: 0 }}><h1 className="title">{title}</h1><div className="tag">{tag}</div></div>
    {act}
  </div>
);
const CT = { ok: "مرتبط بمسار", plan: "تكامل مخطّط", gap: "فجوة خلفية" };
export const tagFor = (c) => `${roles[c.role] || "كل الأدوار"} · ${c.ph === "MVP" ? "MVP" : "لاحقاً"} · ${CT[c.c]}`;

// With a filter active, `rows` is a subset of the loaded rows; map back to the loaded index to find the record id.
const rowIndex = (shown, all, i) => all.indexOf(shown[i]);

function openDlg(setDlg, d) { setDlg({ ...d, cancel: d.danger ? "إبقاء" : "إلغاء" }); }

// ---------- table pages: filters live in the URL so they survive opening a record and coming back ----------
export function TablePage({ cfg }) {
  const { ps, setDlg } = useApp();
  const auth = useAuth();
  const [sp, setSp] = useSearchParams();
  const f = sp.get("f") || "الكل";
  // With a real session the rows come from the API; otherwise the synthetic fixtures are used.
  const live = auth.live && isLive(cfg.id) && (isPublicTable(cfg.id) || !!auth.session);
  const params = useParams();
  const lr = useLiveRows(cfg.id, live, params);
  let rows = live ? lr.rows : cfg.rows;
  const filtered = cfg.fcol != null && f !== "الكل";
  if (filtered) rows = rows.filter((r) => String(r[cfg.fcol]).startsWith(f));
  if (!live && ps === "empty") rows = [];
  // A table-level dialog action is a fixture demo (it acts on a made-up first row). Live rows open their own detail screen to act on.
  const act = cfg.act && !(live && cfg.act.dlg) && (cfg.act.to
    ? <Btn kind="primary" lg to={live && cfg.act.live && params.id ? hrefId(cfg.act.live, params.id) : href(cfg.act.to)}>{cfg.act.l}</Btn>
    : <Btn kind="primary" lg onClick={() => openDlg(setDlg, cfg.act.dlg)}>{cfg.act.l}</Btn>);
  const head = <PageHead title={cfg.t} tag={tagFor(cfg)} act={act} />;
  if (live && lr.status === "loading") return <>{head}<Skeleton /></>;
  if (live && lr.status === "error" && !lr.rows.length) {
    const denied = lr.error?.status === 403 || lr.error?.status === 404;
    return (
      <>{head}
        <Banner tone={denied ? "warn" : "err"} icon={denied ? "lock" : "error"}>
          {denied ? "لا يتضمن دورك أو نطاقك هذه القائمة. لا نكشف وجود السجلات." : lr.error?.status === 0 ? "تعذّر الاتصال بالخادم. لم تُفقد أي بيانات." : `تعذّر تحميل القائمة. ${lr.error?.detail || ""}`}
        </Banner>
        {!denied && <Btn lg onClick={lr.reload}>إعادة المحاولة</Btn>}
      </>
    );
  }
  return (
    <>
      {head}
      {live && lr.status === "error" && <Banner tone="offline" icon="cloud_off">تعذّر التحديث. تُعرض آخر بيانات محمّلة، وقت التحميل {when(lr.at)}.</Banner>}
      {cfg.fcol != null && (
        <div style={{ marginBottom: 12 }}>
          <Chips label="تصفية الحالة" items={["الكل", ...cfg.filt].map((l) => [l, l])} value={f} onPick={(l) => setSp(l === "الكل" ? {} : { f: l }, { replace: true })} />
        </div>
      )}
      {rows.length === 0
        ? <div className="empty"><Icon name="inbox" size="xl" /><h2>{filtered ? "لا نتائج لهذه التصفية" : "لا توجد سجلات بعد"}</h2><p>{filtered ? (live && lr.next ? "التصفية تُطبَّق على ما حُمِّل فقط. حمّل المزيد." : "غيّر التصفية أو اختر «الكل».") : "عندما تُضاف سجلات ضمن نطاقك ستظهر هنا."}</p></div>
        : <DataTable cols={cfg.cols} rows={rows} to={live ? (lr.to ? (i) => hrefId(lr.to, lr.ids[rowIndex(rows, lr.rows, i)]) : undefined) : cfg.rowTo ? href(cfg.rowTo) : undefined} footer={!live} />}
      {live && rows.length > 0 && (
        <div className="tfoot">
          <span>المعروض {rows.length}{lr.next ? "" : " · نهاية القائمة"} · آخر تحديث {when(lr.at)}</span>
          {lr.next ? <Btn onClick={lr.more} disabled={lr.status === "more"}>{lr.status === "more" ? "جارٍ التحميل…" : "تحميل المزيد"}</Btn> : <Btn onClick={lr.reload}>تحديث</Btn>}
        </div>
      )}
      {cfg.note && <div className="note">{cfg.note}</div>}
    </>
  );
}

// ---------- detail pages ----------
function Section({ s }) {
  return (
    <section className="sec">
      <h2>{s.t}</h2>
      {s.type === "text" && (
        <>
          <p className="text">{s.b}</p>
          {s.a && <div style={{ marginTop: 12 }}><Btn to={s.a[2] || href(s.a[1])}>{s.a[0]}</Btn></div>}
        </>
      )}
      {s.type === "steps" && (
        <div className="steps">{s.items.map(([t, d], i) => <div className={`step ${d ? "done" : ""}`} key={i}><span className="mark" aria-hidden="true" /><span>{t}{d ? "" : " (لم يُؤكَّد)"}</span></div>)}</div>
      )}
      {s.type === "table" && <DataTable cols={s.cols} rows={s.rows} small />}
    </section>
  );
}

function dynamic(cfg, stage) {
  const N = stageNums(stage), s = stage;
  if (cfg.type === "need") return {
    title: "تفاصيل الاحتياج · بطانيات",
    kv: [["المادة", "بطانيات"], ["الأولوية", "عاجل"], ["التوثيق", "موثّق|ok"], ["التلبية", s >= 5 ? "جزئي|warn" : "مفتوح|info"], ["الحادثة", "فيضانات الجزائر العاصمة"]],
    secs: [
      { type: "table", t: "الكميات (منفصلة، لا تُدمج)", cols: ["البند", "الكمية"], rows: [["المطلوب الموثّق", "100"], ["المؤكَّد بتسليم موثّق", `${N.conf}`], ["المخصّص غير المُسلَّم", `${N.alloc}`], ["التعهد المعلّق (غير المستلم)", `${N.pend}`], ["المستلم فعلياً من التبرعات", `${N.rec}`], ["المُبلَّغ تسليمه بانتظار التحقق", `${N.rep}`], ["المتبقي فعلياً", `${N.rem}`], ["غير المغطّى (محسوب في الواجهة)", `${N.unc}`]] },
      { type: "table", t: "سجل المراجعات", cols: ["#", "الكمية", "الأولوية", "المبرّر"], rows: [["1", "100", "عاجل", "تحقق ميداني"]] },
    ],
    note: "الاستلام لا يسدّ الاحتياج، والتسليم المؤكَّد وحده يسدّه. غير المغطّى يُحسب هنا لأن الخلفية لا تعيده.",
    acts: [{ l: "إضافة مراجعة", k: "p", to: "S07" }, { l: "بعثة جديدة", k: "s", to: "S16" }],
  };
  if (cfg.type === "mission") return {
    title: "توزيع البطانيات · الجزائر العاصمة",
    kv: [["النوع", "سلع"], ["الحالة", "قيد التنفيذ|ok"], ["الموعد النهائي", "11 ديسمبر · 18:00"], ["الحادثة", "فيضانات الجزائر العاصمة"]],
    secs: [
      { type: "table", t: "التخصيصات", cols: ["المادة", "محجوز", "مُرسَل", "مؤكَّد", "الحالة"], rows: [["بطانيات · BT-117", s < 2 ? "40" : "90", s >= 3 ? "90" : "0", s >= 5 ? "90" : "0", s >= 5 ? "مؤكَّد|ok" : s >= 3 ? "مُرسَل|info" : "محجوز|warn"]] },
      { type: "table", t: "الفريق", cols: ["المتطوع", "الدور", "الحالة"], rows: s < 2 ? [["لا إسنادات بعد", "—", "—"]] : [["كريم مداني", "سائق وموزّع", s >= 3 ? "مقبول|ok" : "معروض|warn"]] },
      { type: "text", t: "المرشّحون", b: "المتطوعون المؤهلون والمتاحون يُعرضون بحداثة بياناتهم.", a: ["عرض المرشّحين", "S18"] },
    ],
    acts: [
      { l: s < 2 ? "تخصيص دفعة جديدة" : "عرض إسناد على متطوع", k: "p", dlg: { t: s < 2 ? "تخصيص مخزون" : "عرض الإسناد", b: s < 2 ? "اختر الدفعة والكمية. يُرفض التخصيص إن تجاوز المتاح أو غير المغطّى." : "سيُرسل العرض إلى كريم مداني بعد التحقق من المؤهل والتوفر.", ok: "تأكيد", msg: "تم التنفيذ", qty: s < 2 } },
      { l: "إجراء على البعثة", k: "s", dlg: { t: "إجراء على البعثة", b: "اختر الإجراء واكتب السبب.", ok: "تأكيد", msg: "تم تحديث البعثة", opts: ["بدء", "إكمال", "فشل", "إلغاء"], reason: 1 } },
    ],
  };
  const reported = s >= 4 && s < 5;
  return {
    title: "مراجعة تسليم · HO-0042",
    kv: [["البعثة", "توزيع البطانيات"], ["المرجع", "HO-0042|ltr"], ["المُبلِّغ", "كريم مداني"], ["الحالة", s >= 5 ? "مؤكَّد|ok" : s >= 4 ? "مُبلَّغ|warn" : "لا تقرير|mute"], ["الدليل", "مذكّرة تسليم موقّعة"]],
    secs: [
      { type: "table", t: "السطور", cols: ["التخصيص", "مُرسَل", "مُبلَّغ", "مؤكَّد"], rows: [["بطانيات · BT-117", "90", s >= 4 ? "90" : "—", s >= 5 ? "90" : "—"]] },
      { type: "text", t: s >= 5 ? "تم التأكيد" : reported ? "بانتظار تحقق مخوّل" : "لا تقرير بعد", b: s >= 5 ? "حُدّث الاحتياج والمخزون بالكمية المؤكَّدة فقط." : reported ? "تم الإبلاغ عن التسليم، بانتظار التحقق. لا يتغيّر الاحتياج حتى يُؤكَّد." : "ينتظر تقرير المتطوع (V04)." },
    ],
    acts: reported ? [
      { l: "تأكيد التسليم", k: "p", dlg: { t: "تأكيد التسليم", b: "أدخل الكمية المؤكَّدة لكل تخصيص. لا تتجاوز المُرسَل.", ok: "تأكيد", msg: "أُكِّد التسليم 90 وحُدّث الاحتياج", qty: 1, adv: 5, to: "S06" } },
      { l: "رفض التقرير", k: "d", dlg: { t: "رفض التقرير", b: "اكتب السبب. يبقى التقرير مسجلاً.", ok: "رفض", msg: "رُفض التقرير", danger: 1, reason: 1 } },
    ] : [],
  };
}

export function DetailPage({ cfg }) {
  const { ps, role, stage, setDlg, tip } = useApp();
  const auth = useAuth();
  const params = useParams();
  const nav = useNavigate();
  // With a real session and a live builder for this screen, the record comes from the API.
  const live = auth.live && !!auth.session && hasLiveDetail(cfg.id) && !!params.id;
  const ld = useLiveDetail(cfg.id, params.id, live, { tip, nav });
  if (live && !ld.d) {
    if (ld.status === "loading") return <><PageHead title={cfg.t} tag={tagFor(cfg)} /><Skeleton /></>;
    const denied = ld.error?.status === 403 || ld.error?.status === 404;
    return (
      <><PageHead title={cfg.t} tag={tagFor(cfg)} />
        <Banner tone={denied ? "warn" : "err"} icon={denied ? "lock" : "error"}>{denied ? "لا يتضمن دورك أو نطاقك هذا السجل، أو لم يعد موجوداً. لا نكشف وجود السجلات." : ld.error?.status === 0 ? "تعذّر الاتصال بالخادم. حاول مجدداً." : "تعذّر تحميل السجل."}</Banner>
        {!denied && <Btn lg onClick={ld.reload}>إعادة المحاولة</Btn>}
      </>
    );
  }
  const d = live ? ld.d : ["need", "mission", "delivery"].includes(cfg.type) ? dynamic(cfg, stage) : { title: cfg.t, kv: cfg.kv || [], secs: cfg.secs || [], acts: cfg.acts || [], note: cfg.note };
  const acts = d.acts.filter((a) => !a.roles || a.roles.includes(role));
  const run = (a) => {
    if (ps === "offline" && a.dlg) return tip("تعذّر الاتصال. الإجراء معطّل مؤقتاً.");
    if (a.dlg) return openDlg(setDlg, a.dlg);
  };
  return (
    <>
      <PageHead title={d.title} tag={tagFor(cfg)} />
      <div className="detail">
        <div className="aside">
          <div>
            {d.kv.map(([l, v]) => <div className="kvrow" key={l}><span>{l}</span><span><Cell v={v} /></span></div>)}
          </div>
          {acts.length > 0 && (
            <div className="actions">
              {acts.map((a) => (a.to || a.path) && !a.dlg
                ? <Btn key={a.l} kind={TONE[a.k]} lg to={a.path || href(a.to)}>{a.l}</Btn>
                : <Btn key={a.l} kind={TONE[a.k]} lg onClick={() => run(a)}>{a.l}</Btn>)}
            </div>
          )}
        </div>
        <div className="body">
          {d.secs.map((s) => <Section key={s.t} s={s} />)}
          {d.note && <div className="note" style={{ marginTop: 0 }}>{d.note}</div>}
        </div>
      </div>
    </>
  );
}

// ---------- forms ----------
export function FormPage({ cfg }) {
  const { ps, invState, setInvState, done, setDone, advance, setRole, ctx } = useApp();
  const auth = useAuth();
  const nav = useNavigate();
  const params = useParams();
  const [sp] = useSearchParams();
  const [busy, setBusy] = useState(false);
  const liveForm = auth.live && (cfg.id === "A01" || cfg.id === "A02");
  const [vals, setVals] = useState({});
  const [errs, setErrs] = useState({});
  const [formErr, setFormErr] = useState("");
  const [review, setReview] = useState(false);
  // A data form (live definition in api/forms.js): the fields, option lists and defaults come from the API.
  const df = auth.live && !!auth.session && hasLiveForm(cfg.id);
  const [lf, setLf] = useState(null);
  const [doneTo, setDoneTo] = useState(null);
  useEffect(() => {
    if (!df) return;
    let off = false;
    setLf(null);
    (async () => {
      try {
        const L = await lookups();
        const r = await FORMS[cfg.id].load({ L, user: auth.user, memberships: auth.memberships, ctx, params, sp });
        if (off) return;
        setLf({ status: "ok", ...r });
        setVals(r.values ? Object.fromEntries(r.values.map((v, i) => [i, v])) : {});
      } catch (error) { if (!off) setLf({ status: "error", error }); }
    })();
    return () => { off = true; };
  }, [df, cfg.id, params.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const dep = df && lf?.dependent ? lf.dependent(vals) : {};
  const fields = df ? (lf?.fields || []).map((f, i) => (dep[i] ? { ...f, o: dep[i] } : f)) : cfg.fields || [];
  const show = (f, v) => (f.t === "select" ? (f.o.find((o) => Array.isArray(o) && o[0] === v)?.[1] ?? v) : f.t === "check" ? (v ? "نعم" : "لا") : v);
  const doneMsg = done[cfg.id];
  const set = (i, v) => { setVals((x) => ({ ...x, [i]: v, ...Object.fromEntries((lf?.resets?.[i] || []).map((j) => [j, ""])) })); setErrs((x) => ({ ...x, [i]: "" })); };

  const submit = () => {
    const e = {};
    fields.forEach((f, i) => { if (f.req && f.t !== "check" && !(vals[i] || "").toString().trim()) e[i] = "هذا الحقل مطلوب"; });
    if (Object.keys(e).length) { setErrs(e); setFormErr("أكمل الحقول المطلوبة. لم يُرسل شيء."); return; }
    if (cfg.review && !review) { setReview(true); setFormErr(""); return; }
    if (liveForm) return submitLive();
    if (df) return submitData();
    if (ps === "offline") return setFormErr("تعذّر الاتصال. بياناتك محفوظة في النموذج، أعد المحاولة عند عودة الاتصال.");
    if (ps === "conflict") return setFormErr("تغيّر السجل أثناء عملك (STALE_VERSION). حدّث الصفحة ثم أعد الإرسال.");
    if (ps === "error") return setFormErr("تعذّر الحفظ. حاول مجدداً. لم تُفقد بياناتك.");
    if (cfg.inv && !liveForm && invState !== "valid") return setFormErr({ invalid: "رمز الدعوة غير صالح.", used: "استُهلك هذا الرمز مسبقاً.", expired: "انتهت صلاحية الدعوة. اطلب دعوة جديدة من مسؤول منظمتك." }[invState]);
    setFormErr("");
    setDone((d) => ({ ...d, [cfg.id]: cfg.submit.ok }));
    advance(cfg.submit.adv);
  };
  const submitData = async () => {
    setBusy(true); setFormErr("");
    try {
      const L = await lookups();
      const res = await FORMS[cfg.id].submit(fields.map((_, i) => vals[i] ?? ""), lf.meta, { L, user: auth.user, memberships: auth.memberships, ctx, params });
      setDone((d) => ({ ...d, [cfg.id]: res.ok })); setDoneTo(res.to || null); setReview(false);
    } catch (e) {
      const code = e.code && e.code !== "ERROR" && e.code !== "VALIDATION" ? ` (${e.code})` : "";
      setFormErr(e.status === 0 ? "تعذّر الاتصال. بياناتك محفوظة في النموذج، أعد المحاولة."
        : e.status === 403 ? `لا تملك صلاحية هذا الإجراء${code}.`
        : e.status === 409 ? `الحالة الحالية لا تسمح بهذا الإجراء${code}. ${typeof e.detail === "string" ? e.detail : ""} حدّث الصفحة ثم أعد الإرسال.`
        : `تعذّر الحفظ${code}. ${typeof e.detail === "string" ? e.detail : ""} لم تُفقد بياناتك.`);
      setReview(false);
    } finally { setBusy(false); }
  };
  // Real sign-in and invitation enrollment. Errors keep the typed values; the password is never echoed.
  const submitLive = async () => {
    setBusy(true); setFormErr("");
    try {
      if (cfg.id === "A01") {
        const { ms, adm } = await auth.login(vals[0].trim(), vals[1]);
        if (adm) { setRole("adm"); return nav(href(home.adm)); }
        if (ms.length === 0) { await auth.logout(); return setFormErr("لا توجد عضوية نشطة لحسابك. تواصل مع مسؤول منظمتك."); }
        if (ms.length === 1) { const r = UI_ROLE[ms[0].org_role] || "rep"; setRole(r); return nav(href(home[r])); }
        return nav(href("A03"));
      }
      await auth.enroll({ token: vals[0].trim(), full_name: vals[1].trim(), phone: (vals[2] || "").trim() || null, password: vals[3] });
      setDone((d) => ({ ...d, [cfg.id]: cfg.submit.ok }));
    } catch (e) {
      const m = {
        INVALID_CREDENTIALS: "البريد الإلكتروني أو كلمة المرور غير صحيحة.",
        INVITATION_INVALID: "رمز الدعوة غير صالح أو منتهي أو مستهلك. اطلب دعوة جديدة من مسؤول منظمتك.",
        ACCOUNT_EXISTS: "يوجد حساب بهذا البريد. سجّل الدخول بدلاً من ذلك.",
        VALIDATION: "تحقق من الحقول: كلمة المرور من 8 إلى 72 بايت وبريد صحيح.",
        NETWORK: "تعذّر الاتصال بالخادم. بياناتك محفوظة في النموذج، أعد المحاولة.",
      }[e.code];
      setFormErr(m || `تعذّر إكمال الطلب. ${typeof e.detail === "string" ? e.detail : ""}`);
    } finally { setBusy(false); }
  };
  const next = () => { setDone((d) => ({ ...d, [cfg.id]: "" })); setReview(false); if (df && doneTo) return nav(doneTo); if (cfg.submit.to) nav(href(liveForm && cfg.id === "A02" ? "A01" : cfg.submit.to)); };

  if (df && !lf) return <div className="formbox"><div style={{ marginBottom: 20 }}><h1 className="title">{cfg.t}</h1></div><Skeleton /></div>;
  if (df && lf.status === "error") return <div className="formbox"><h1 className="title">{cfg.t}</h1><Banner tone={lf.error?.status === 403 || lf.error?.status === 404 ? "warn" : "err"} icon="error">{lf.error?.status === 403 || lf.error?.status === 404 ? "لا يتضمن دورك أو نطاقك هذه العملية، أو لم يعد السجل موجوداً." : "تعذّر تحميل النموذج. حاول مجدداً."}</Banner></div>;
  const head = (
    <div style={{ marginBottom: cfg.bare ? 16 : 20 }}>
      <h1 className="title">{cfg.t}</h1><div className="tag">{tagFor(cfg)}</div>
    </div>
  );
  return (
    <>
      {ps === "offline" && <Banner tone="offline" icon="cloud_off">تعذّر الاتصال. بياناتك محفوظة في النموذج. الإرسال معطّل حتى عودة الاتصال.</Banner>}
      <div className={`formbox ${cfg.bare ? "bare" : ""}`}>
        {head}
        {doneMsg ? (
          <>
            <div className="banner ok" role="status" style={{ padding: 16 }}><Icon name="check_circle" size="lg" /><span style={{ fontSize: 16, lineHeight: "26px" }}>{doneMsg}</span></div>
            <Btn kind="primary" lg onClick={next}>متابعة</Btn>
          </>
        ) : (
          <form onSubmit={(e) => { e.preventDefault(); submit(); }} noValidate>
            {cfg.warn && <div className="banner warn"><Icon name="warning" /><span>{cfg.warn}</span></div>}
            {df && lf?.warn && <div className="banner warn" role="status"><Icon name="warning" /><span>{lf.warn}</span></div>}
            {cfg.gap && !liveForm && <div className="banner info"><Icon name="info" /><span>{cfg.gap}</span></div>}
            {cfg.inv && !liveForm && (
              <div className="chips" style={{ marginBottom: 16 }}>
                <span className="chiplabel" style={{ fontSize: 13 }}>حالة الدعوة (للتجربة):</span>
                <Chips small label="حالة الدعوة" items={[["valid", "صالحة"], ["invalid", "غير صالحة"], ["used", "مستهلكة"], ["expired", "منتهية"]]} value={invState} onPick={setInvState} />
              </div>
            )}
            {review ? (
              <div className="review">
                <div>راجع البيانات قبل الإرسال</div>
                {fields.map((f, i) => <div className="kvrow" key={i}><span>{f.l}</span><span>{show(f, vals[i]) || "—"}</span></div>)}
              </div>
            ) : fields.map((f, i) => <Field key={i} id={`${cfg.id}-${i}`} f={f} v={vals[i] || ""} err={errs[i]} on={(v) => set(i, v)} />)}
            {formErr && <div className="banner err" role="alert"><Icon name="error" /><span>{formErr}</span></div>}
            <div className="formactions">
              {review && <Btn lg onClick={() => setReview(false)}>تعديل</Btn>}
              <button type="submit" className="btn primary lg" disabled={busy} aria-disabled={ps === "offline" && !liveForm}>{busy ? "جارٍ الإرسال…" : review ? "تأكيد الإرسال" : cfg.submit.l}</button>
            </div>
            {cfg.links && <div className="formlinks">{cfg.links.map(([l, to]) => <Link key={to} to={href(to)}>{l}</Link>)}</div>}
          </form>
        )}
      </div>
      {cfg.secs && (
        <div style={{ marginTop: 32, maxWidth: 720 }}>
          <Section s={cfg.secs[0]} />
          {cfg.note && <div className="note">{cfg.note}</div>}
        </div>
      )}
    </>
  );
}

function Field({ id, f, v, err, on }) {
  const common = { id, "aria-invalid": !!err, "aria-describedby": [f.h && `${id}-h`, err && `${id}-e`].filter(Boolean).join(" ") || undefined, value: v, onChange: (e) => on(e.target.value) };
  let control;
  if (f.t === "select") control = <select className="select" {...common}><option value="">اختر…</option>{f.o.map((o) => (Array.isArray(o) ? <option key={o[0]} value={o[0]}>{o[1]}</option> : <option key={o}>{o}</option>))}</select>;
  else if (f.t === "area") control = <textarea className="textarea" {...common} />;
  else if (f.t === "check") control = <label className="check"><input type="checkbox" id={id} checked={v === "1"} onChange={(e) => on(e.target.checked ? "1" : "")} />نعم</label>;
  else if (f.t === "ltr") control = <input className="input latin" dir="ltr" placeholder={f.ph} {...common} />;
  else if (f.t === "pass") control = <input className="input latin" type="password" dir="ltr" autoComplete="current-password" {...common} />;
  else if (f.t === "date" || f.t === "datetime") control = <input className="input latin" type={f.t === "date" ? "date" : "datetime-local"} dir="ltr" {...common} />;
  else if (f.t === "number") control = <input className="input latin" type="number" inputMode="numeric" dir="ltr" {...common} />;
  else control = <input className="input" placeholder={f.ph} {...common} />;
  return (
    <div className="field">
      <label htmlFor={id}>{f.l}{f.req && <span className="req" aria-hidden="true"> *</span>}</label>
      {control}
      {f.h && <div className="hint" id={`${id}-h`}>{f.h}</div>}
      {err && <div className="ferr" id={`${id}-e`}><Icon name="error" size="sm" />{err}</div>}
    </div>
  );
}

// ---------- dashboards ----------
const DOT = { ok: "ok", warn: "warn", err: "err", info: "info", mute: "mute" };
export function DashPage({ cfg }) {
  const { ps } = useApp();
  const auth = useAuth();
  const live = auth.live && !!auth.session && hasLiveDash(cfg.id);
  const ld = useLiveDash(cfg.id, live);
  if (live && ld.status === "loading") return <><PageHead title={cfg.t} tag={tagFor(cfg)} /><Skeleton /></>;
  const blocks = live ? ld.blocks : cfg.blocks;
  return (
    <>
      <PageHead title={cfg.t} tag={tagFor(cfg)} />
      <div className="dash">
        {blocks.map((b) => (
          <section key={b.t}>
            <div className="dhead"><h2>{b.t}</h2><Link to={href(b.to)}>عرض الكل</Link></div>
            {(!live && ps === "empty" ? [] : b.rows).map((r, i) => (
              <Link key={r[0] + i} to={r[4] || href(r[3])} className="drow"><span className={`dot lg ${DOT[r[2]]}`} aria-hidden="true" /><span className="l">{r[0]}</span><span className="v">{r[1]}</span></Link>
            ))}
            {b.denied && <p className="muted" style={{ padding: "16px 0", fontSize: 14 }}>لا يتضمن دورك هذه القائمة.</p>}
            {!b.denied && ((!live && ps === "empty") || b.rows.length === 0) && <p className="muted" style={{ padding: "16px 0", fontSize: 14 }}>{b.failed ? "تعذّر تحميل هذه القائمة." : "لا شيء ينتظر هنا."}</p>}
          </section>
        ))}
      </div>
      <div className="note" style={{ marginTop: 20 }}>{live ? `لا توجد عدّادات إجمالية في الخلفية، لذلك تُعرض أول العناصر من كل قائمة فقط. آخر تحديث ${when(ld.at)}.` : cfg.note || "آخر تحديث 14:15. الأرقام الإجمالية غير متاحة من الخلفية، لذلك تُعرض أول عناصر كل قائمة فقط."}</div>
    </>
  );
}

// ---------- workspace picker ----------
export function ScopesPage() {
  const { setRole, setCtx } = useApp();
  const auth = useAuth();
  const nav = useNavigate();
  const fixtures = [["جمعية الأمل للإغاثة", "الجزائر العاصمة", "مشغّل", "aso"], ["جمعية الأمل للإغاثة", "وهران", "مراسل", "rep"], ["جمعية النور الخيرية", "الجزائر العاصمة", "متطوع", "vol"]];
  const live = auth.live && !!auth.session;
  const rows = live ? auth.memberships.map((m) => [m.org_name, m.region_name, ORG_ROLE_AR[m.org_role] || m.org_role, UI_ROLE[m.org_role] || "rep"]) : fixtures;
  if (live && !auth.ready) return <div className="narrow"><Skeleton /></div>;
  return (
    <div className="narrow">
      <h1 className="title">اختر مساحة العمل</h1>
      <p className="soft" style={{ marginTop: 4 }}>{rows.length > 1 ? "لديك عضويات متعددة. اختر المنظمة والمنطقة التي تعمل ضمنها." : "عضويتك النشطة"}</p>
      {live && rows.length === 0 && <Banner tone="warn" icon="info">لا توجد عضوية نشطة لحسابك. تواصل مع مسؤول منظمتك.</Banner>}
      <div className="scopelist">
        {rows.map(([org, reg, role, r], i) => (
          <Link key={org + reg + i} className="scope" to={href(home[r])} onClick={() => { setRole(r); setCtx(String(i)); }}>
            <div style={{ flex: 1 }}><div className="o">{org}</div><div className="r">{reg} · دورك: {role}</div></div><Icon name="chevron_left" size="lg" />
          </Link>
        ))}
      </div>
    </div>
  );
}
