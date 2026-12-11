import { Link, useSearchParams } from "react-router-dom";
import { useApp } from "../state/store.jsx";
import { screens, roles } from "../data/screens.js";
import { href } from "../lib/links.js";
import { Chips } from "../components/ui.jsx";

const STATES = {
  table: "تحميل · فارغ · فارغ بعد التصفية · خطأ · ممنوع · غير متصل", detail: "تحميل · ممنوع · تعارض إصدار · غير متصل · نجاح إجراء",
  form: "تحقق · إرسال · نجاح · خطأ API · تعارض · غير متصل", dash: "تحميل · فارغ · خطأ · غير متصل", home: "تحميل · فارغ · خطأ",
  pledge: "3 خطوات · رفض السعة · غير متصل", pledgestatus: "فعّال · جزئي · منتهٍ · ملغى", need: "كميات حسب مرحلة السيناريو",
  mission: "كميات حسب مرحلة السيناريو", delivery: "مُبلَّغ · مؤكَّد · تعارض", scopes: "عدة عضويات", index: "—", walk: "—",
};
const GAPS = [
  ["تسجيل الدخول والخروج وكلمة المرور والجلسة.", "لا مسار /session/login ولا logout ولا /me ولا استعادة. A01 وA04 مصمّمتان وتحملان الوسم."],
  ["فرض الصلاحيات.", "التسجيل في api.py لا يثبت فرض الأدوار والنطاقات. لا تُعدّ العمليات الخاصة جاهزة للربط قبل التحقق من الخادم."],
  ["مسارات /wasl.", "وثائق 02 تذكر /wasl/batches وغيره، والخلفية تعرض /offline للقراءة فقط. لا رفع ولا سحب ولا رفع أدلة."],
  ["/operations.", "غير موجود؛ تُركَّب لوحات العمليات من عدة قوائم وبلا عدّادات إجمالية."],
  ["العروض العامة.", "PublicOfferRead يعيد المعرّفات دون اسم المادة ولا تفاصيل نقطة الجمع. تُجلب من /items و/collection-points وهما غير معرّفين كمسارين عامين."],
  ["النماذج المقيّدة.", "الموقع الدقيق وملاحظات البلاغ وبيانات المستفيد ونص الملاحظات لا تعيدها المسارات."],
  ["الدليل الموقّع والسياسات.", "لا مسارات. D13 صفحة حالة فقط."],
  ["الإشعارات والتحقق وتغيير كلمة المرور.", "غير موجودة في أي مصدر، لذلك لم تُصمَّم لها شاشات."],
];
const AUDIT = [
  ["RTL.", "كل الصفحات dir=rtl وlang=ar-DZ. الأرقام والمعرّفات والرموز داخل عزل LTR."],
  ["الاتساق.", "ألوان الجدول المعتمد فقط، الأحمر لـSOS وللرفض/الخطأ بحد وتظليل، الحالة بنقطة لونية مع نص."],
  ["الاستجابة.", "1440 شريط جانبي، 768 درج وجداول بتمرير أفقي، 390 صفوف مكدّسة."],
  ["لوحة المفاتيح.", "كل عنصر تفاعلي بتركيز ظاهر ودور مناسب."],
  ["الخصوصية.", "صفحات المتبرع بلا أي معرّف خاص. رمز الإدارة لا يظهر في الرابط."],
  ["غير متصل.", "الإجراءات تُعطَّل وتُحفظ المدخلات، ولا يُعرض نجاح قبل التأكيد."],
];
const DOT = { ok: "ok", plan: "info", gap: "warn" };
const CL = { ok: "مرتبط", plan: "مخطّط", gap: "فجوة" };

export function IndexPage() {
  const [sp, setSp] = useSearchParams();
  const F = sp.get("role") || "all";
  const n = (fn) => screens.filter(fn).length;
  const rows = screens.filter((s) => F === "all" || s.role === F || (F !== "pub" && s.role === "all"));
  return (
    <>
      <h1 className="title">فهرس الشاشات ومصفوفة التغطية</h1>
      <p className="lead2">الشاشات {screens.length}: MVP {n((s) => s.ph === "MVP")}، لاحقاً {n((s) => s.ph === "Later")}، مرتبطة بمسار {n((s) => s.c === "ok")}، تكامل مخطّط {n((s) => s.c === "plan")}، فجوة {n((s) => s.c === "gap")}. كل صف يفتح الشاشة.</p>
      <div style={{ marginBottom: 12 }}>
        <Chips small label="تصفية الدور" items={[["all", "الكل"], ...Object.entries(roles)]} value={F} onPick={(k) => setSp(k === "all" ? {} : { role: k }, { replace: true })} />
      </div>
      <div className="tablewrap" tabIndex={0} role="region" aria-label="جدول الشاشات، يمكن تمريره أفقياً">
        <div className="idx">
          <div className="tr head"><span>المعرّف</span><span>الشاشة</span><span>الدور</span><span>المسار / نقطة النهاية</span><span>المرحلة</span><span>العقد</span><span>الحالات المطلوبة</span></div>
          {rows.map((s) => (
            <Link key={s.id} to={href(s.id)} className="tr">
              <span className="sid">{s.id}</span><span style={{ fontWeight: 600 }}>{s.t}</span><span>{roles[s.role] || "كل الأدوار"}</span>
              <span className="api">{s.h && s.h !== "—" ? s.h.split(" | ")[1] : "—"}</span><span>{s.ph === "MVP" ? "MVP" : "لاحقاً"}</span>
              <span className="stat"><span className={`dot ${DOT[s.c]}`} />{CL[s.c]}</span><span className="soft">{STATES[s.type] || "—"}</span>
            </Link>
          ))}
        </div>
      </div>
      <h2 className="h2">سجل الفجوات والتناقضات</h2>
      <div className="list-plain">{GAPS.map(([t, b]) => <div key={t}><b>{t}</b> <span className="soft">{b}</span></div>)}</div>
      <h2 className="h2">تدقيق الاتساق</h2>
      <div className="list-plain">{AUDIT.map(([t, b]) => <div key={t}><b>{t}</b> <span className="soft">{b}</span></div>)}</div>
    </>
  );
}

export function WalkPage() {
  const { stage, reset } = useApp();
  const w1 = [
    [0, "احتاج موثّق: 100 بطانية، منها 40 مخصّصة", "افتح الاحتياج وراقب الكميات المنفصلة.", "S06"],
    [1, "تعهد عام بـ60", "من النواقص ← تعهد ← تأكيد.", "P01"],
    [2, "استلام فعلي لـ50 وتخصيصها", "تسجيل الاستلام يحوّل التعهد إلى مخزون. تنقضي الـ10 المتبقية لاحقاً.", "S13"],
    [3, "عرض إسناد وقبول المتطوع ثم الإرسال", "من عروض المهام ← قبول (بوصفك متطوعاً).", "V02"],
    [4, "تقرير تسليم 90 (بانتظار التحقق)", "نموذج تقرير التسليم.", "V04"],
    [5, "تأكيد مخوّل لـ90", "من التسليمات ← تأكيد.", "S19"],
    [5, "المتبقي الفعلي 10 وغير المغطّى 10", "العودة إلى الاحتياج.", "S06"],
  ];
  const w2 = [
    ["نداء Android يصل إلى قائمة المنسّق", "النقل والاستلام دليل فقط.", "C03"], ["الخط الزمني ومصدر كل حدث", "ما يعود من الإنقاذ مؤقت ولا يغلق.", "C04"],
    ["مراجعة أدلة الإنقاذ", "توثيق أو رفض الدليل المحلي.", "C07"], ["قرار التعارض مع الاحتفاظ بالطرفين", "المصدر ووقت الاستلام ظاهران.", "C09"], ["تأكيد نتيجة الخدمة", "الإغلاق بتوقيع المنصة بعد الاعتماد.", "C10"],
  ];
  return (
    <>
      <h1 className="title">السيناريوهان المترابطان</h1>
      <p className="lead2" style={{ marginBottom: 20 }}>كل خطوة تفتح الشاشة الفعلية. الأرقام في الاحتياج والمخزون والتسليم تتغير فعلاً كلما أتممت خطوة.</p>
      <div className="walk">
        <section>
          <div className="dhead"><h2>1 · من الاحتياج إلى التسليم</h2><button type="button" className="linkbtn" onClick={reset}>إعادة الضبط</button></div>
          {w1.map(([n, t, b, to], i) => <Link key={i} to={href(to)} className={`wstep ${stage >= n ? "done" : ""}`}><span className="mark" aria-hidden="true" /><div><div className="t">{t}{stage >= n ? <span className="sr"> (تمّت)</span> : null}</div><div className="b">{b}</div></div></Link>)}
        </section>
        <section>
          <div className="dhead"><h2>2 · من نداء الاستغاثة إلى النتيجة</h2></div>
          {w2.map(([t, b, to]) => <Link key={t} to={href(to)} className="wstep"><span className="mark" aria-hidden="true" /><div><div className="t">{t}</div><div className="b">{b}</div></div></Link>)}
        </section>
      </div>
    </>
  );
}
