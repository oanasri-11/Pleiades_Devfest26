import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useApp } from "../state/store.jsx";
import { getOffers, createPledge, pledgeStatus, cancelPledge } from "../api/public.js";
import { when } from "../api/live.js";
import { savePledge, savedPledges } from "../lib/pledges.js";
import { href } from "../lib/links.js";
import { Banner, Btn, Chips, Icon, Skeleton } from "../components/ui.jsx";

// Public donor pages backed by the real API (VITE_USE_API=1). /public/offers exposes IDs, not names: until a safe public
// projection adds item, region and collection-point labels (gap register), the cards show quantity band, unit and a short ID.
const short = (id) => String(id).slice(0, 4).toUpperCase();
const errMsg = (e) => (e.status === 0 ? "تعذّر الاتصال. لم يُسجَّل شيء وبياناتك محفوظة." : e.status === 409 ? "تغيّرت السعة: لا تتّسع نقطة الجمع لهذه الكمية الآن. جرّب كمية أقل أو عرضاً آخر." : e.status === 422 ? "الكمية غير صالحة. اكتب عدداً صحيحاً موجباً." : e.status === 404 ? "لم يعد هذا العرض متاحاً." : `تعذّر إكمال الطلب. ${typeof e.detail === "string" ? e.detail : ""}`);

function useOffers() {
  const [s, setS] = useState({ status: "loading", items: [], error: null, at: null });
  const load = useCallback(() => {
    setS((x) => ({ ...x, status: "loading", error: null }));
    getOffers().then((items) => setS({ status: "ok", items, error: null, at: new Date() })).catch((error) => setS((x) => ({ ...x, status: "error", error })));
  }, []);
  useEffect(load, [load]);
  return { ...s, reload: load };
}

export function LiveHome() {
  const [sp, setSp] = useSearchParams();
  const o = useOffers();
  const regionIds = [...new Set(o.items.map((x) => x.region_id))];
  const reg = sp.get("region") || "";
  const list = o.items.filter((x) => !reg || x.region_id === reg);
  return (
    <div className="pubhome">
      {o.status === "error" && <Banner tone={o.error?.status === 0 ? "offline" : "err"} icon={o.error?.status === 0 ? "cloud_off" : "error"}>{o.error?.status === 0 ? "تعذّر الاتصال." : "تعذّر تحميل النواقص."} <button type="button" className="btn" onClick={o.reload}>إعادة المحاولة</button></Banner>}
      <h1>احتياجات موثّقة تنتظر تبرعك</h1>
      <p className="lead">تحقّق منها فريق ميداني. الكميات نطاقات تقريبية حمايةً للخصوصية، ولا تظهر بيانات أي أسرة. اختر احتياجاً وتعهّد بكمية، ثم سلّمها إلى نقطة جمع.</p>
      {regionIds.length > 1 && (
        <div className="chips" style={{ marginTop: 24 }}>
          <span className="chiplabel">المنطقة</span>
          <Chips label="المنطقة" items={[["", "الكل"], ...regionIds.map((r, i) => [r, `منطقة ${i + 1}`])]} value={reg} onPick={(r) => setSp(r ? { region: r } : {}, { replace: true })} />
        </div>
      )}
      {o.status === "loading" && <Skeleton />}
      {o.status === "ok" && <div className="muted num" style={{ marginTop: 8, fontSize: 12 }}>آخر تحديث {when(o.at)} · المعروض {list.length} من {o.items.length}</div>}
      <div className="offers">
        {list.map((x, i) => (
          <Link key={x.offer_ref} to={`/offers/${x.offer_ref}`} state={{ from: sp.toString() }} className="offer">
            <div style={{ flex: 1, minWidth: 0 }}>
              <div className="item">احتياج موثّق <bdi dir="ltr" className="mono" style={{ fontSize: 14 }}>#{short(x.item_id)}</bdi></div>
              <div className="need">تحتاج من <bdi dir="ltr" className="num">{x.quantity_band}</bdi> {x.canonical_unit}</div>
              <div className="where">منطقة {regionIds.indexOf(x.region_id) + 1} · محدَّث {when(x.as_of)}</div>
            </div>
            <Icon name="chevron_left" size="lg" mirror={false} />
          </Link>
        ))}
      </div>
      {o.status === "ok" && list.length === 0 && <p style={{ padding: "32px 0", fontSize: 16 }} className="soft">لا توجد احتياجات موثّقة الآن. شكراً لاهتمامك.</p>}
      <div className="note">أسماء المواد والمناطق ونقاط الجمع غير متاحة بعد من الواجهة العامة للخادم (فجوة مسجّلة). تظهر نقطة الجمع وعنوانها بعد تسجيل التعهد.</div>
    </div>
  );
}

const TITLES = ["تفاصيل الاحتياج", "كمية التعهد", "تم تسجيل التعهد"];

export function LivePledge() {
  const { ref } = useParams();
  const { advance } = useApp();
  const o = useOffers();
  const offer = o.items.find((x) => x.offer_ref === ref);
  const [step, setStep] = useState(0);
  const [qty, setQty] = useState(1);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [made, setMade] = useState(null);
  const set = (v) => { setQty(Math.max(1, Math.min(100000, Number(v) || 1))); setErr(""); };

  const confirm = async () => {
    setBusy(true); setErr("");
    try {
      const r = await createPledge({ offer_ref: offer.offer_ref, collection_point_id: offer.collection_point_id, quantity: qty });
      savePledge({ id: r.pledge_id, token: r.management_token, drop_off_ref: r.drop_off_ref, at: new Date().toISOString() });
      setMade(r); setStep(2); advance(1);
    } catch (e) { setErr(errMsg(e)); } finally { setBusy(false); }
  };

  if (o.status === "loading") return <div className="narrow"><Skeleton /></div>;
  if (o.status === "error") return <div className="narrow"><Banner tone="err" icon="error">{errMsg(o.error)}</Banner><Btn lg onClick={o.reload}>إعادة المحاولة</Btn></div>;
  if (!offer && step < 2) return <div className="narrow"><h1 className="title">هذا العرض لم يعد متاحاً</h1><p className="soft">اكتملت التغطية أو تغيّرت الاحتياجات. اختر عرضاً آخر.</p><Btn kind="primary" lg to={href("P01")}>العودة إلى النواقص</Btn></div>;
  return (
    <div className="narrow">
      <div className="stepno">الخطوة {step + 1} من 3</div>
      <h1 className="title">{TITLES[step]}</h1>
      {offer && <div className="dneed">تحتاج من <bdi dir="ltr" className="num">{offer.quantity_band}</bdi> {offer.canonical_unit}</div>}
      {step === 0 && (
        <>
          <div className="dlist"><div className="row">يُسجَّل التعهد كنيّة. بعد التأكيد ستظهر نقطة الجمع وعنوانها وساعاتها ومرجع الإسقاط الذي تعرضه للموظف.</div></div>
          <div style={{ marginTop: 24 }}><Btn kind="primary" lg block onClick={() => setStep(1)}>تحديد الكمية</Btn></div>
        </>
      )}
      {step === 1 && (
        <>
          <label className="chiplabel" htmlFor="qty" style={{ display: "block", marginTop: 24 }}>الكمية التي تتعهد بها</label>
          <div className="stepper">
            <button type="button" className="sbtn" aria-label="زيادة" onClick={() => set(qty + 10)}><Icon name="add" size="lg" /></button>
            <div><input id="qty" inputMode="numeric" value={qty} onChange={(e) => set(e.target.value.replace(/\D/g, ""))} /><div className="unit">{offer.canonical_unit}</div></div>
            <button type="button" className="sbtn" aria-label="إنقاص" onClick={() => set(qty - 10)}><Icon name="remove" size="lg" /></button>
          </div>
          {err && <div className="banner err" role="alert" style={{ marginTop: 12 }}><Icon name="error" /><span>{err}</span></div>}
          <div className="formactions" style={{ marginTop: 20 }}>
            <Btn lg onClick={() => { setStep(0); setErr(""); }}>رجوع</Btn>
            <Btn kind="primary" lg onClick={confirm} disabled={busy}>{busy ? "جارٍ التسجيل…" : "تأكيد التعهد"}</Btn>
          </div>
        </>
      )}
      {step === 2 && made && (
        <>
          <div className="banner ok" style={{ marginTop: 24 }}><Icon name="check_circle" size="lg" /><span style={{ fontSize: 16 }}>سُجّل تعهدك بـ <span className="num">{made.accepted_quantity}</span> {offer?.canonical_unit}{made.accepted_quantity < qty ? ` (قُبل جزء مما طلبت حسب السعة المتاحة)` : ""}. التعهد نيّة، ولا يُحتسب مستلماً إلا بعد أن يسجّل الفريق الاستلام الفعلي.</span></div>
          <div className="dlist" style={{ marginTop: 20 }}>
            <div className="row"><div className="muted">مرجع الإسقاط (يُعرض للموظف في نقطة الجمع)</div><div className="dropref">{made.drop_off_ref}</div></div>
            <div className="row split"><span className="muted">ينتهي</span><b>{when(made.expires_at)}</b></div>
            <div className="row">حُفظ رمز إدارة التعهد على هذا الجهاز. لا يظهر في الرابط، ولا تُشاركه مع أحد.</div>
          </div>
          <div className="formactions" style={{ marginTop: 20 }}>
            <Btn kind="primary" lg to={href("P03")} style={{ flex: "none" }}>عرض حالة التعهد</Btn>
            <Btn lg to={href("P01")} style={{ flex: "none" }}>العودة إلى النواقص</Btn>
          </div>
        </>
      )}
    </div>
  );
}

const ST = {
  active: ["فعّال", "info", "لم يُستلم شيء بعد. سلّم الكمية قبل انتهاء المهلة."],
  partially_received: ["مستلم جزئياً", "warn", "استلم الفريق جزءاً من الكمية. المتبقي ينتهي مع المهلة ما لم يُسلَّم."],
  received: ["مستلم بالكامل", "ok", "شكراً لك. سجّل الفريق استلام الكمية كاملة."],
  expired: ["منتهٍ", "mute", "انتهت المهلة. المستلم محفوظ، وسقط غير المستلم."],
  cancelled: ["ملغى", "mute", "أُلغي المتبقي. المستلم فعلياً يبقى مسجلاً."],
};

export function LiveStatus() {
  const { setDlg, tip } = useApp();
  const saved = savedPledges();
  const [idx, setIdx] = useState(0);
  const cur = saved[idx];
  const [s, setS] = useState({ status: cur ? "loading" : "none", data: null, error: null });
  const load = useCallback(() => {
    if (!cur) return;
    setS((x) => ({ ...x, status: "loading", error: null }));
    pledgeStatus(cur.id, cur.token).then((data) => setS({ status: "ok", data, error: null })).catch((error) => setS((x) => ({ ...x, status: "error", error })));
  }, [cur?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(load, [load]);

  if (!cur) return <div className="narrow-lg"><h1 className="title">حالة تعهدي</h1><div className="empty"><Icon name="receipt_long" size="xl" /><h2>لا يوجد تعهد على هذا الجهاز</h2><p>يُحفظ رمز إدارة التعهد على الجهاز الذي سجّلت منه. سجّل تعهداً جديداً من صفحة النواقص.</p><Btn kind="primary" lg to={href("P01")}>عرض النواقص</Btn></div></div>;
  if (s.status === "loading") return <div className="narrow-lg"><Skeleton /></div>;
  if (s.status === "error") return <div className="narrow-lg"><h1 className="title">حالة تعهدي</h1><Banner tone={s.error?.status === 0 ? "offline" : "err"} icon="cloud_off">{s.error?.status === 0 ? "تعذّر الاتصال. حاول مجدداً." : s.error?.status === 404 || s.error?.status === 403 ? "لم يُعثر على التعهد. قد يكون الرمز غير صالح." : "تعذّر تحميل الحالة."}</Banner><Btn lg onClick={load}>إعادة المحاولة</Btn></div>;
  const d = s.data;
  const m = ST[d.status] || [d.status, "mute", ""];
  const pct = Math.round((d.received_total / d.pledged_total) * 100);
  const cancellable = d.status === "active" || d.status === "partially_received";
  return (
    <div className="narrow-lg">
      <h1 className="title">حالة تعهدي</h1>
      <div className="tag">المصدر: رمز الإدارة المحفوظ على هذا الجهاز. لا حساب مطلوب.</div>
      {saved.length > 1 && <div className="chips" style={{ marginTop: 12 }}><Chips small label="تعهداتي" items={saved.map((p, i) => [String(i), p.drop_off_ref])} value={String(idx)} onPick={(i) => setIdx(+i)} /></div>}
      <div className="ditem"><bdi dir="ltr" className="mono" style={{ fontSize: 18 }}>{d.drop_off_ref}</bdi></div>
      <div className="statusline"><span className={`dot lg ${m[1]}`} />{m[0]}</div>
      <div className="metrics">
        <div><div className="k">المتعهَّد به</div><div className="v">{d.pledged_total}</div></div>
        <div><div className="k">المستلم</div><div className="v">{d.received_total}</div></div>
        <div><div className="k">المتبقي</div><div className="v">{d.outstanding_total}</div></div>
      </div>
      <div className="bar" role="progressbar" aria-valuenow={pct} aria-valuemin="0" aria-valuemax="100" aria-label="نسبة المستلم"><i style={{ width: `${pct}%` }} /></div>
      <p className="soft" style={{ marginTop: 16, fontSize: 14 }}>{m[2]} ينتهي في {when(d.expires_at)}.</p>
      <div className="dlist" style={{ marginTop: 12 }}>
        <div className="row"><b>{d.collection_point_name}</b>{d.public_address ? ` · ${d.public_address}` : ""}</div>
        {d.handling_instructions && <div className="row">{d.handling_instructions}</div>}
      </div>
      {cancellable && (
        <div style={{ marginTop: 20 }}>
          <Btn kind="danger" lg onClick={() => setDlg({
            t: "إلغاء المتبقي من التعهد؟", b: `يُلغى غير المستلم فقط (${d.outstanding_total}). ما استُلم فعلاً يبقى مسجلاً.`, ok: "إلغاء المتبقي", cancel: "إبقاء التعهد", danger: 1,
            run: async () => { await cancelPledge(cur.id, cur.token); tip("أُلغي المتبقي من التعهد"); load(); },
          })}>إلغاء المتبقي</Btn>
        </div>
      )}
    </div>
  );
}
