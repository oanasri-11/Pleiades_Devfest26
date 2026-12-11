import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useApp } from "../state/store.jsx";
import { OFFERS, REGIONS, DROP_REF } from "../data/fixtures.js";
import { href } from "../lib/links.js";
import { Banner, Btn, Chips, Icon, Skeleton } from "../components/ui.jsx";

export function PublicHome() {
  const { ps } = useApp();
  const [sp, setSp] = useSearchParams();
  const reg = sp.get("region") || "الكل";
  if (ps === "loading") return <div className="pubhome"><Skeleton /></div>;
  let list = OFFERS.filter((o) => reg === "الكل" || o.reg === reg);
  if (ps === "empty") list = [];
  return (
    <div className="pubhome">
      {ps === "error" && <Banner tone="err" icon="error">تعذّر تحميل النواقص. حاول مجدداً. آخر تحديث ناجح 14:15.</Banner>}
      {ps === "offline" && <Banner tone="offline" icon="cloud_off">تعذّر الاتصال. آخر تحديث 14:15. تُعرض آخر بيانات محمّلة.</Banner>}
      <h1>احتياجات موثّقة تنتظر تبرعك</h1>
      <p className="lead">تحقّق منها فريق ميداني. الكميات نطاقات تقريبية حمايةً للخصوصية، ولا تظهر بيانات أي أسرة. اختر احتياجاً وتعهّد بكمية، ثم سلّمها إلى نقطة جمع.</p>
      <div className="chips" style={{ marginTop: 24 }}>
        <span className="chiplabel" id="reg-l">المنطقة</span>
        <Chips label="المنطقة" items={REGIONS.map((r) => [r, r])} value={reg} onPick={(r) => setSp(r === "الكل" ? {} : { region: r }, { replace: true })} />
      </div>
      <div className="muted num" style={{ marginTop: 8, fontSize: 12 }}>آخر تحديث 14:15 · المعروض {list.length} من {OFFERS.length}</div>
      <div className="offers">
        {list.map((o) => (
          <Link key={o.ref} to={`/offers/${o.ref}`} state={{ from: sp.toString() }} className="offer">
            <div style={{ flex: 1, minWidth: 0 }}>
              <div className="item">{o.item}</div>
              <div className="need">تحتاج من {o.band} {o.unit}</div>
              <div className="where">{o.reg} · {o.pt}</div>
            </div>
            <Icon name="chevron_left" size="lg" mirror={false} />
          </Link>
        ))}
      </div>
      {list.length === 0 && ps !== "error" && <p style={{ padding: "32px 0", fontSize: 16 }} className="soft">لا توجد احتياجات موثّقة في هذه المنطقة الآن. شكراً لاهتمامك.</p>}
    </div>
  );
}

const TITLES = ["تفاصيل الاحتياج ونقطة الجمع", "كمية التعهد", "تم تسجيل التعهد"];

export function Pledge() {
  const { ref } = useParams();
  const { ps, advance } = useApp();
  const nav = useNavigate();
  const o = OFFERS.find((x) => x.ref === ref) || OFFERS[0];
  const [step, setStep] = useState(0);
  const [qty, setQty] = useState(60);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (v) => { setQty(Math.max(1, Math.min(100000, Number(v) || 1))); setErr(""); };

  const confirm = () => {
    if (ps === "offline") return setErr("تعذّر الاتصال. لم يُسجَّل التعهد.");
    if (ps === "error") return setErr("تعذّر تسجيل التعهد. حاول مجدداً.");
    if (qty > o.cap) return setErr(`تغيّرت السعة (409): لا تتّسع نقطة الجمع لهذه الكمية. الحد الحالي ${o.cap}. جرّب كمية أقل أو عرضاً آخر.`);
    setBusy(true);
    setTimeout(() => { setBusy(false); setStep(2); if (o.ref === "bt-alg") advance(1); }, 350);
  };
  return (
    <div className="narrow">
      <div className="stepno">الخطوة {step + 1} من 3</div>
      <h1 className="title">{TITLES[step]}</h1>
      <div className="ditem">{o.item}</div>
      <div className="dneed">تحتاج من {o.band} {o.unit} · {o.reg}</div>

      {step === 0 && (
        <>
          <div className="dlist">
            <div className="row"><div className="k">نقطة الجمع</div><div className="big">{o.pt}</div><div>{o.addr}</div></div>
            <div className="row split"><span className="muted">ساعات الاستلام</span><b className="num">{o.hours}</b></div>
            <div className="row">{o.ins}</div>
          </div>
          <div style={{ marginTop: 24 }}><Btn kind="primary" lg block onClick={() => setStep(1)}>تحديد الكمية</Btn></div>
        </>
      )}
      {step === 1 && (
        <>
          <label className="chiplabel" htmlFor="qty" style={{ display: "block", marginTop: 24 }}>الكمية التي تتعهد بها</label>
          <div className="stepper">
            <button type="button" className="sbtn" aria-label="زيادة" onClick={() => set(qty + 10)}><Icon name="add" size="lg" /></button>
            <div><input id="qty" inputMode="numeric" value={qty} onChange={(e) => set(e.target.value.replace(/\D/g, ""))} aria-describedby="qty-h" /><div className="unit">{o.unit}</div></div>
            <button type="button" className="sbtn" aria-label="إنقاص" onClick={() => set(qty - 10)}><Icon name="remove" size="lg" /></button>
          </div>
          <div className="dlist" style={{ marginTop: 20 }}>
            <div className="row split"><span className="muted">التسليم إلى</span><b>{o.pt}</b></div>
            <div className="row split"><span className="muted">ينتهي التعهد</span><b>بعد 72 ساعة</b></div>
          </div>
          {err && <div className="banner err" role="alert" style={{ marginTop: 12 }}><Icon name="error" /><span>{err}</span></div>}
          <div className="formactions" style={{ marginTop: 20 }}>
            <Btn lg onClick={() => { setStep(0); setErr(""); }}>رجوع</Btn>
            <Btn kind="primary" lg onClick={confirm} aria-disabled={busy}>{busy ? "جارٍ التسجيل…" : "تأكيد التعهد"}</Btn>
          </div>
          <div className="hint" id="qty-h" style={{ marginTop: 8 }}>للتجربة: ارفع الكمية فوق {o.cap} لرؤية رفض السعة (409).</div>
        </>
      )}
      {step === 2 && (
        <>
          <div className="banner ok" style={{ marginTop: 24 }}><Icon name="check_circle" size="lg" /><span style={{ fontSize: 16 }}>سُجّل تعهدك بـ <span className="num">{qty}</span> {o.unit}. التعهد نيّة، ولا يُحتسب مستلماً إلا بعد أن يسجّل الفريق الاستلام الفعلي.</span></div>
          <div className="dlist" style={{ marginTop: 20 }}>
            <div className="row"><div className="muted">مرجع الإسقاط (يُعرض للموظف في نقطة الجمع)</div><div className="dropref">{DROP_REF}</div></div>
            <div className="row split"><span className="muted">ينتهي</span><b>14 ديسمبر 2026 · 14:20</b></div>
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
  active: { l: "فعّال", d: "info", rec: 0, out: 60, n: "لم يُستلم شيء بعد. سلّم الكمية قبل انتهاء المهلة." },
  partial: { l: "مستلم جزئياً", d: "warn", rec: 50, out: 10, n: "استلم الفريق 50 من 60 فعلياً. تنتهي الـ10 المتبقية في 14 ديسمبر ما لم تُسلَّم." },
  expired: { l: "منتهٍ", d: "mute", rec: 50, out: 0, n: "انتهت المهلة. المستلم محفوظ، وسقطت الـ10 غير المستلمة." },
  cancelled: { l: "ملغى", d: "mute", rec: 50, out: 0, n: "ألغيتَ المتبقي. المستلم فعلياً يبقى مسجلاً." },
};

export function PledgeStatus() {
  const { pstat, setPstat, setDlg, ps } = useApp();
  if (ps === "loading") return <div className="narrow-lg"><Skeleton /></div>;
  const m = ST[pstat];
  return (
    <div className="narrow-lg">
      {ps === "offline" && <Banner tone="offline" icon="cloud_off">تعذّر الاتصال. آخر تحديث 14:15. الإلغاء معطّل مؤقتاً.</Banner>}
      <h1 className="title">حالة تعهدي</h1>
      <div className="tag">المصدر: رمز الإدارة المحفوظ على هذا الجهاز. لا حساب مطلوب.</div>
      <div className="chips" style={{ marginTop: 16 }}>
        <span className="chiplabel">عرض حالة (للتجربة):</span>
        <Chips small label="حالة التعهد" items={Object.entries(ST).map(([k, v]) => [k, v.l])} value={pstat} onPick={setPstat} />
      </div>
      <div className="ditem">بطانيات · <bdi dir="ltr" className="mono" style={{ fontSize: 18 }}>{DROP_REF}</bdi></div>
      <div className="statusline"><span className={`dot lg ${m.d}`} />{m.l}</div>
      <div className="metrics">
        <div><div className="k">المتعهَّد به</div><div className="v">60</div></div>
        <div><div className="k">المستلم</div><div className="v">{m.rec}</div></div>
        <div><div className="k">المتبقي</div><div className="v">{m.out}</div></div>
      </div>
      <div className="bar" role="progressbar" aria-valuenow={Math.round((m.rec / 60) * 100)} aria-valuemin="0" aria-valuemax="100" aria-label="نسبة المستلم"><i style={{ width: `${Math.round((m.rec / 60) * 100)}%` }} /></div>
      <p className="soft" style={{ marginTop: 16, fontSize: 14 }}>{m.n}</p>
      <div className="dlist" style={{ marginTop: 12 }}><div className="row">مركز الأمل · باب الزوار · شارع الاستقلال، الجزائر العاصمة · 9:00 – 17:00</div></div>
      {(pstat === "active" || pstat === "partial") && (
        <div style={{ marginTop: 20 }}>
          <Btn kind="danger" lg disabled={ps === "offline"} onClick={() => setDlg({ t: "إلغاء المتبقي من التعهد؟", b: "يُلغى غير المستلم فقط (10 قطع). ما استُلم فعلاً يبقى مسجلاً.", ok: "إلغاء المتبقي", cancel: "إبقاء التعهد", msg: "أُلغي المتبقي من التعهد", cancelPledge: 1 })}>إلغاء المتبقي</Btn>
        </div>
      )}
    </div>
  );
}
