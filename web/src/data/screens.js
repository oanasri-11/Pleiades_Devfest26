// Screen inventory. One entry per route; the generic page types (table, detail, form, dash) render from this data.
// Cell strings may end in "|tone" (ok, warn, err, info, mute) or "|ltr" (isolated LTR run).
// c: contract status  ok = backed by a route, plan = planned integration, gap = backend gap.
// h: handoff note  Entity | Method path | Request/response | Validation | Permission.
const T = (id, t, o) => ({ id, t, type: "table", ...o });
const D = (id, t, o) => ({ id, t, type: "detail", ...o });
const F = (id, t, o) => ({ id, t, type: "form", ...o });
const H = (id, t, o) => ({ id, t, type: "dash", ...o });
const REG = ["الجزائر العاصمة", "وهران", "قسنطينة", "سطيف"];

export const screens = [
  { id: "P01", t: "النواقص المؤكدة", type: "home", role: "pub", rt: "/", c: "ok", ph: "MVP", h: "PublicOffer | GET /public/offers?region_id&item_id | → {offer_ref, region_id, item_id, canonical_unit, quantity_band, collection_point_id, as_of} | الفلاتر اختيارية | عامة" },
  { id: "P02", t: "التعهّد بالتبرع", type: "pledge", role: "pub", rt: "/offers/:ref", c: "ok", ph: "MVP", h: "PledgeGroup | POST /public/pledges | {offer_ref, collection_point_id, quantity 1..100000} → {pledge_id, accepted_quantity, expires_at, drop_off_ref, management_token} | الكمية موجبة وتخضع للسعة | عامة" },
  { id: "P03", t: "حالة تعهدي", type: "pledgestatus", role: "pub", rt: "/pledges", c: "ok", ph: "MVP", h: "PledgeGroup | POST /public/pledges/{id}/status و /cancel | {management_token} → {status, pledged_total, received_total, outstanding_total, expires_at, drop_off_ref, collection_point_name} | الرمز في الجسم لا في الرابط | حامل الرمز" },
  T("P04", "الملخّص العام للاحتياج", {
    role: "pub", rt: "/statistics", c: "ok", ph: "MVP",
    h: "PublicStatistics | GET /public/statistics | → [{region_id, verified_open|null, verified_partial|null, verified_fulfilled|null, as_of}] | القيم الصغيرة null تُعرض «—» | عامة",
    cols: ["المنطقة", "مفتوح", "جزئي", "مُلبّى"],
    rows: [["الجزائر العاصمة", "42", "18", "61"], ["وهران", "—", "9", "27"], ["قسنطينة", "14", "—", "33"], ["سطيف", "—", "—", "12"]],
    note: "تُخفى الأعداد الصغيرة حمايةً للخصوصية. آخر تحديث 14:15.",
  }),

  F("A01", "دخول الفريق", {
    role: "pub", rt: "/sign-in", c: "ok", ph: "MVP",
    h: "User, UserSession | POST /session/login | {email, password} → {access_token, token_type, expires_at, session_id, user} | البريد صحيح، كلمة المرور غير فارغة | عامة",
    fields: [{ l: "البريد الإلكتروني", t: "ltr", ph: "name@example.org", req: 1 }, { l: "كلمة المرور", t: "pass", req: 1 }],
    submit: { l: "دخول", ok: "تم التحقق من الحساب", to: "A03" }, bare: 1,
    links: [["نسيت كلمة المرور؟", "A04"], ["لديّ دعوة تسجيل", "A02"]],
    gap: "في وضع العرض بلا خادم يُحاكى الدخول. مع VITE_USE_API=1 يُستخدم POST /session/login فعلاً. استعادة كلمة المرور ما زالت بلا مسار.",
  }),
  F("A02", "التسجيل بدعوة", {
    role: "pub", rt: "/enroll", c: "ok", ph: "MVP",
    h: "EnrollmentInvitation, User | POST /session/enroll | {token, password 8..72, full_name, phone?} → UserRead | الرمز أحادي الاستخدام | عامة",
    fields: [
      { l: "رمز الدعوة", t: "ltr", ph: "kQ3x-9TfLm2_vA8d", req: 1 },
      { l: "الاسم الكامل", t: "text", req: 1 },
      { l: "رقم الهاتف (اختياري)", t: "ltr", ph: "+213 550 12 34 56" },
      { l: "كلمة المرور", t: "pass", req: 1, h: "8 إلى 72 بايت. الحرف العربي يُحتسب بايتين." },
    ],
    submit: { l: "إنشاء الحساب", ok: "تم إنشاء حسابك", to: "A03" }, bare: 1, inv: 1, links: [["لديّ حساب", "A01"]],
  }),
  { id: "A03", t: "اختيار مساحة العمل", type: "scopes", role: "all", rt: "/workspace", c: "ok", ph: "MVP", h: "Membership | GET /memberships?user_id&membership_status=active | → [{organization_id, region_id, org_role, status}] | عضوية نشطة فقط | المستخدم نفسه" },
  D("A04", "نتائج الجلسة", {
    role: "all", rt: "/session", c: "gap", ph: "MVP",
    h: "UserSession | POST /session/logout (204) | حالات واجهة: انتهاء الجلسة (401)، ممنوع (403)، غير متاح | الرمز يُسحب من الخادم ثم من المتصفح | —",
    secs: [
      { type: "text", t: "انتهت جلستك", b: "لأمانك أُنهيت الجلسة. سجّل الدخول للمتابعة وسنعيدك إلى الصفحة التي كنت فيها.", a: ["سجّل الدخول", "A01"] },
      { type: "text", t: "لا تملك صلاحية هذا الإجراء", b: "حسابك لا يتضمن صلاحية على هذه الصفحة أو هذا النطاق. تواصل مع مسؤول منظمتك.", a: ["العودة", "A03"] },
      { type: "text", t: "الخدمة غير متاحة الآن", b: "تعذّر الاتصال بالخادم. بياناتك المدخلة محفوظة. آخر تحديث ناجح 14:15.", a: ["إعادة المحاولة", "A03"] },
      { type: "text", t: "تسجيل الخروج", b: "أُنهيت جلستك وسُحب رمز الدخول.", a: ["العودة إلى الصفحة العامة", "P01"] },
    ],
  }),

  T("R01", "البلاغات", {
    role: "rep", rt: "/reports", c: "ok", ph: "MVP",
    h: "Report | GET /reports?incident_id&region_id&verification_status | → Page<ReportOperationalRead> | مفتاح الصفحات next_cursor | المراسل ضمن النطاق (لا مرشّح بالمُرسِل)",
    cols: ["المرجع", "الفئة", "الاستعجال (كما أُبلِغ)", "المصدر", "الحالة", "وقت الملاحظة"], fcol: 4, filt: ["مُبلَّغ عنه", "موثّق", "مرفوض"],
    rows: [
      ["BL-2041|ltr", "مياه", "عاجل", "مراسل مجتمعي", "مُبلَّغ عنه|info", "14:05"],
      ["BL-2040|ltr", "بطانيات ومستلزمات", "عادي", "طاقم ميداني", "موثّق|ok", "13:40"],
      ["BL-2037|ltr", "غذاء", "عاجل", "مراسل مجتمعي", "موثّق|ok", "11:15"],
      ["BL-2033|ltr", "طبي", "حرج", "منظمة شريكة", "مرفوض|err", "أمس"],
      ["BL-2029|ltr", "مأوى", "عادي", "مراسل مجتمعي", "مُبلَّغ عنه|info", "أمس"],
    ],
    act: { l: "بلاغ جديد", to: "R02" }, rowTo: "R03", unsent: 1,
  }),
  F("R02", "بلاغ ميداني جديد", {
    role: "rep", rt: "/reports/new", c: "ok", ph: "MVP",
    h: "Report | POST /reports | {incident_id, region_id, beneficiary_id?, source_type, reported_category, reported_urgency, reported_quantity?, location_text≤200, latitude?, longitude?, notes≤5000, observed_at} → ReportOperationalRead | الكمية ≥0 أو فارغة | مراسل/مقيّم",
    fields: [
      { l: "الحادثة", t: "select", o: ["فيضانات الجزائر العاصمة · نشطة", "زلزال سطيف · قيد المتابعة"], req: 1 },
      { l: "المنطقة", t: "select", o: REG, req: 1 },
      { l: "نوع المصدر", t: "select", o: ["مراسل مجتمعي", "طاقم ميداني", "منظمة شريكة"], req: 1 },
      { l: "فئة الاحتياج", t: "select", o: ["مياه", "غذاء", "طبي", "مأوى", "بطانيات ومستلزمات", "نظافة", "إنقاذ", "أخرى"], req: 1 },
      { l: "الاستعجال كما تراه", t: "select", o: ["عادي", "عاجل", "حرج"], req: 1 },
      { l: "الكمية (اختياري)", t: "number", h: "اتركه فارغاً إن كانت الكمية غير معروفة. لا تُملأ بصفر." },
      { l: "وصف الموقع", t: "text", h: "حتى 200 حرف. لا حاجة إلى هوية المستفيد أو هاتفه." },
      { l: "ملاحظات", t: "area" },
      { l: "وقت الملاحظة", t: "text", ph: "11 ديسمبر 2026 · 14:05", req: 1 },
    ],
    submit: { l: "مراجعة وإرسال", ok: "تم استلام البلاغ، وهو قيد المراجعة", to: "R01" }, review: 1,
  }),
  D("R03", "تفاصيل البلاغ", {
    role: "all", rt: "/reports/:id", c: "ok", ph: "MVP",
    h: "Report, ReportIncidentLink | GET /reports/{id}, POST /reports/{id}/review | {expected_version, verification_status: verified|rejected, review_reason≤2000} → ReportOperationalRead | موثِّق غير المُرسِل | مراجع مخوّل",
    kv: [["المرجع", "BL-2041|ltr"], ["الحالة", "مُبلَّغ عنه|info"], ["الفئة", "مياه"], ["الاستعجال (كما أُبلِغ)", "عاجل"], ["الكمية المُبلَّغ بها", "غير معروفة"], ["المصدر", "مراسل مجتمعي"], ["وقت الملاحظة", "14:05"], ["وقت التسجيل", "14:11"]],
    secs: [
      { type: "table", t: "سجل الربط بالحوادث", cols: ["من", "إلى", "السبب", "الوقت"], rows: [["—", "فيضانات الجزائر العاصمة", "الربط الأولي", "14:11"]] },
      { type: "text", t: "الموقع الدقيق والملاحظات", b: "لا يعيدهما المسار الحالي. تُعرض للمراجع المخوَّل عند إتاحة النموذج المقيّد.", gapnote: 1 },
    ],
    acts: [
      { l: "مراجعة البلاغ", k: "p", roles: ["aso", "crd"], dlg: { t: "قرار مراجعة البلاغ", b: "اختر القرار واكتب السبب. يُسجَّل القرار باسمك ولا يمكن لمُرسِل البلاغ مراجعته.", ok: "حفظ القرار", msg: "تم حفظ القرار", opts: ["توثيق", "رفض"], reason: 1 } },
      { l: "إنشاء احتياج", k: "s", roles: ["aso"], to: "S07" },
    ],
  }),
  T("R04", "التقييمات", {
    role: "rep", rt: "/assessments", c: "ok", ph: "Later", h: "Assessment | GET /assessments | → Page<AssessmentRead> | — | مقيّم",
    cols: ["المنطقة", "التغطية", "المقام السكاني", "الفترة", "التوثيق"],
    rows: [["الجزائر العاصمة", "حي باب الزوار", "1200 فرد", "9–10 ديسمبر", "موثّق|ok"], ["وهران", "حي الحمري", "غير معروف", "10 ديسمبر", "مُبلَّغ عنه|info"], ["سطيف", "—", "غير معروف", "—", "غير مقيَّم|mute"]],
    act: { l: "تقييم جديد", to: "R05" }, note: "المنطقة غير المقيَّمة تُعرض «غير معروف» وليست صفراً.",
  }),
  F("R05", "تقييم ميداني جديد", {
    role: "rep", rt: "/assessments/new", c: "ok", ph: "Later",
    h: "Assessment | POST /assessments | {region_id, coverage_area_label, population_denominator, period_start, period_end, observer_type, observed_at, summary 1..10000} → AssessmentRead | summary مطلوب | مقيّم",
    fields: [{ l: "المنطقة", t: "select", o: REG, req: 1 }, { l: "وصف مساحة التغطية", t: "text" }, { l: "المقام السكاني", t: "number", h: "عدد السكان المشمولين بالتقييم إن عُرف." }, { l: "الفترة", t: "text", ph: "9–10 ديسمبر 2026" }, { l: "الملخّص", t: "area", req: 1 }],
    submit: { l: "حفظ التقييم", ok: "سُجّل التقييم وينتظر التوثيق", to: "R04" },
  }),
  T("R06", "المستفيدون", {
    role: "rep", rt: "/beneficiaries", c: "ok", ph: "Later", h: "Beneficiary | GET /beneficiaries | → Page<BeneficiarySummaryRead> (بلا اسم/هاتف) | — | مخوّل",
    cols: ["النوع", "العمر التقريبي", "حجم الأسرة", "المنطقة", "الحالة"],
    rows: [["أسرة", "—", "5", "الجزائر العاصمة", "نشط|ok"], ["فرد", "34", "—", "وهران", "نشط|ok"], ["أسرة", "—", "3", "سطيف", "نشط|ok"]],
    act: { l: "تسجيل مستفيد", to: "R07" }, rowTo: "R08", note: "لا اسم ولا هاتف في القوائم. المستفيد لا يحتاج حساباً أو وثيقة أو رمز QR.",
  }),
  F("R07", "تسجيل مستفيد", {
    role: "rep", rt: "/beneficiaries/new", c: "ok", ph: "Later",
    h: "Beneficiary | POST /beneficiaries | {beneficiary_type, household_size?, approximate_age?, region_id?, location_description?, vulnerability_notes?} → BeneficiarySummaryRead | كل الحقول اختيارية عدا النوع | مخوّل",
    fields: [{ l: "النوع", t: "select", o: ["فرد", "أسرة"], req: 1 }, { l: "العمر التقريبي", t: "number" }, { l: "عدد أفراد الأسرة", t: "number" }, { l: "المنطقة", t: "select", o: REG }, { l: "وصف الموقع", t: "text" }, { l: "ملاحظات الهشاشة", t: "area" }],
    submit: { l: "حفظ", ok: "سُجّل المستفيد", to: "R06" },
  }),
  D("R08", "مراجعة التكرار والربط", {
    role: "rep", rt: "/beneficiaries/:id/duplicates", c: "ok", ph: "Later",
    h: "Beneficiary, IdentityLink | GET /beneficiaries/{id}/duplicate-candidates, POST /identity-links | {source_beneficiary_id, target_beneficiary_id, link_type, reverses_link_id?, reason 1..2000} → IdentityLinkRead | السبب مطلوب | مراجع هوية",
    kv: [["النوع", "أسرة"], ["المنطقة", "الجزائر العاصمة"], ["الحالة", "نشط|ok"]],
    secs: [{ type: "table", t: "مرشّحو التطابق (فئات فقط)", cols: ["السجل", "أسباب التطابق"], rows: [["أسرة · سطيف", "المنطقة، حجم الأسرة"], ["أسرة · الجزائر العاصمة", "الموقع التقريبي"]] }],
    acts: [{ l: "تسجيل قرار الربط", k: "p", dlg: { t: "تسجيل قرار الربط", b: "اختر نوع القرار واكتب السبب. القرار قابل للعكس وسجّله ثابت.", ok: "حفظ القرار", msg: "سُجّل القرار", opts: ["ربط", "دمج", "عكس رابط سابق"], reason: 1 } }],
  }),

  H("S01", "نظرة عامة", {
    role: "aso", rt: "/overview", c: "plan", ph: "MVP",
    h: "Report, Need, Delivery, Mission | عدة GET بصفحات قصيرة | لا يوجد /operations ولا عدّادات | — | مشغّل",
    blocks: [
      { t: "بلاغات تنتظر المراجعة", to: "S02", rows: [["BL-2041 · مياه · عاجل", "14:05", "info", "R03"], ["BL-2029 · مأوى · عادي", "أمس", "info", "R03"]] },
      { t: "تسليم ينتظر التأكيد", to: "S19", rows: [["بعثة توزيع البطانيات · 90 وحدة", "14:40", "warn", "S20"]] },
      { t: "احتياجات مفتوحة", to: "S05", rows: [["بطانيات · المتبقي 10", "مفتوح", "info", "S06"], ["مياه شرب · المتبقي 300", "مفتوح", "info", "S06"]] },
      { t: "بعثات جارية", to: "S15", rows: [["توزيع البطانيات · الجزائر العاصمة", "قيد التنفيذ", "ok", "S17"]] },
    ],
  }),
  T("S02", "مراجعة البلاغات", {
    role: "aso", rt: "/review/reports", c: "ok", ph: "MVP", h: "Report | GET /reports?verification_status=reported | → Page<ReportOperationalRead> | — | مراجع",
    cols: ["المرجع", "الفئة", "الاستعجال (كما أُبلِغ)", "المصدر", "الحالة", "منذ"], fcol: 4, filt: ["مُبلَّغ عنه", "موثّق", "مرفوض"],
    rows: [["BL-2041|ltr", "مياه", "عاجل", "مراسل مجتمعي", "مُبلَّغ عنه|info", "8 د"], ["BL-2029|ltr", "مأوى", "عادي", "مراسل مجتمعي", "مُبلَّغ عنه|warn", "يوم"], ["BL-2040|ltr", "بطانيات ومستلزمات", "عادي", "طاقم ميداني", "موثّق|ok", "35 د"]],
    rowTo: "R03", note: "البلاغ المتأخر يُعلَّم «قديم».",
  }),
  D("S04", "تفاصيل الحادثة", {
    role: "aso", rt: "/incidents/:id", c: "ok", ph: "MVP",
    h: "Incident | GET /incidents/{id} + reports/needs/missions/outcomes بمرشح incident_id | → IncidentRead | — | منسّق/مشغّل ضمن النطاق",
    kv: [["الحادثة", "فيضانات الجزائر العاصمة"], ["الشدّة", "عالية|warn"], ["الحالة", "نشطة|ok"], ["نوع الخطر", "فيضانات"], ["بدأت", "9 ديسمبر 2026"]],
    secs: [
      { type: "table", t: "البلاغات المرتبطة", cols: ["المرجع", "الفئة", "الحالة"], rows: [["BL-2041|ltr", "مياه", "مُبلَّغ عنه|info"], ["BL-2040|ltr", "بطانيات", "موثّق|ok"]] },
      { type: "table", t: "الاحتياجات", cols: ["المادة", "المطلوب", "المؤكَّد", "الحالة"], rows: [["بطانيات", "100", "0", "مفتوح|info"], ["مياه شرب", "500", "200", "جزئي|warn"]] },
      { type: "table", t: "البعثات", cols: ["البعثة", "النوع", "الحالة"], rows: [["توزيع البطانيات", "سلع", "قيد التنفيذ|ok"]] },
    ],
  }),
  T("S05", "الاحتياجات", {
    role: "aso", rt: "/needs", c: "ok", ph: "MVP", h: "Need | GET /needs?verification_status&fulfillment_status | → Page<NeedRead> | — | مخوّل",
    cols: ["المادة / الخدمة", "الأولوية", "المطلوب", "المؤكَّد", "المخصّص", "التلبية"], fcol: 5, filt: ["مفتوح", "جزئي", "مُلبّى"],
    rows: [["بطانيات", "عاجل", "100", "0", "40", "مفتوح|info"], ["مياه شرب", "حرج", "500", "200", "150", "جزئي|warn"], ["مواد نظافة", "عادي", "50", "50", "0", "مُلبّى|ok"], ["إخلاء مبنى (خدمة)", "حرج", "—", "—", "—", "مفتوح|info"]],
    rowTo: "S06", act: { l: "احتياج من بلاغ", to: "S02" },
  }),
  { id: "S06", t: "تفاصيل الاحتياج", type: "need", role: "aso", rt: "/needs/:id", c: "ok", ph: "MVP", h: "Need, NeedRevision | GET /needs/{id}, GET /needs/{id}/revisions | → NeedRead + مراجعات | الكميات منفصلة؛ غير المغطّى محسوب في الواجهة | مخوّل" },
  F("S07", "مراجعة احتياج", {
    role: "aso", rt: "/needs/:id/revise", c: "ok", ph: "MVP",
    h: "NeedRevision | POST /needs/{id}/revisions | {expected_version, target_quantity|null, priority, verification_status, rationale 1..5000} → NeedRevisionRead | تقليل الكمية قد يُنتج حجز مصالحة | موثِّق",
    fields: [{ l: "الكمية المستهدفة", t: "number", h: "فارغ = غير معروفة." }, { l: "الأولوية", t: "select", o: ["عادي", "عاجل", "حرج"], req: 1 }, { l: "حالة التوثيق", t: "select", o: ["موثّق", "مُبلَّغ عنه", "مرفوض"], req: 1 }, { l: "المبرّر", t: "area", req: 1 }],
    submit: { l: "حفظ المراجعة", ok: "أُضيفت مراجعة", to: "S06" }, warn: "إن كانت الكمية الجديدة أقل من المخصّص فقد يُوضع الاحتياج في «حجز مصالحة».",
  }),
  F("S25", "احتياج من بلاغ", {
    role: "aso", rt: "/reports/:id/need", c: "ok", ph: "MVP",
    h: "Need | POST /needs | {incident_id, region_id, subject_type: incident, source_report_id, item_id?, service_scope?, category, priority, required_quantity?, observed_at?} → NeedRead | المادة مطلوبة كي يظهر الاحتياج للمتبرعين | مشغّل",
    fields: [{ l: "المادة", t: "select", o: ["بطانيات", "مياه شرب"] }, { l: "نطاق الخدمة (لاحتياج بلا مادة)", t: "text" }, { l: "الأولوية", t: "select", o: ["عادي", "عاجل", "حرج"], req: 1 }, { l: "الكمية المطلوبة", t: "number" }],
    submit: { l: "إنشاء الاحتياج", ok: "أُنشئ الاحتياج. يظهر للمتبرعين بعد توثيقه.", to: "S05" },
  }),
  T("S08", "المخزون", {
    role: "aso", rt: "/stock", c: "ok", ph: "MVP", h: "LotBalance, Lot | GET /stock?location_id&item_id&available_only | → Page<LotBalanceRead> | المتاح = on_hand − reserved | مدير مخزون",
    cols: ["المادة", "الدفعة", "الموقع", "على اليد", "محجوز", "المتاح", "الانتهاء"],
    rows: [["بطانيات", "BT-117|ltr", "مستودع الجزائر", "200", "90", "110", "—"], ["مياه شرب", "WT-034|ltr", "مستودع الجزائر", "600", "150", "450", "3 مارس 2027"], ["حليب أطفال", "MK-009|ltr", "مخزن وهران", "40", "0", "40", "20 ديسمبر|warn"]],
    rowTo: "S09", act: { l: "تسوية مخزون", to: "S14" },
  }),
  D("S09", "تفاصيل الدفعة", {
    role: "aso", rt: "/lots/:id", c: "ok", ph: "MVP", h: "Lot | GET /lots/{id}, PATCH /lots/{id} | {expiry_date?, condition?, eligibility_status?, notes?} → LotRead | التحويل إلى محجور يستبعدها من الحجز | مدير مخزون",
    kv: [["المادة", "بطانيات"], ["الدفعة", "BT-117|ltr"], ["الحالة", "جيد"], ["الأهلية", "صالحة|ok"], ["استُلمت", "11 ديسمبر · 13:55"]],
    secs: [{ type: "table", t: "آخر الحركات", cols: ["النوع", "الكمية", "السبب", "الوقت"], rows: [["استلام", "+50", "تعهد DR-7K2M9Q", "13:55"], ["حجز", "−90", "بعثة التوزيع", "14:20"]] }],
    acts: [{ l: "تغيير الأهلية", k: "s", dlg: { t: "تغيير أهلية الدفعة", b: "التحويل إلى محجور أو منتهٍ يستبعد الدفعة من أي حجز جديد.", ok: "تأكيد", msg: "حُدّثت الدفعة", opts: ["صالحة", "محجورة", "منتهية"] } }],
  }),
  T("S10", "حركات المخزون", {
    role: "aso", rt: "/stock/movements", c: "ok", ph: "MVP", h: "InventoryMovement | GET /stock/movements?movement_type&lot_id | → Page | قراءة فقط | مخوّل",
    cols: ["النوع", "الكمية", "الدفعة", "الموقع", "السبب", "الوقت"],
    rows: [["استلام", "+50", "BT-117|ltr", "مستودع الجزائر", "تعهد DR-7K2M9Q", "13:55"], ["حجز", "−90", "BT-117|ltr", "مستودع الجزائر", "بعثة التوزيع", "14:20"], ["صرف", "−90", "BT-117|ltr", "عهدة البعثة", "إرسال", "14:30"], ["تسوية", "−2", "WT-034|ltr", "مستودع الجزائر", "تالف", "أمس"]],
  }),
  T("S11", "نقاط الجمع", {
    role: "aso", rt: "/collection-points", c: "ok", ph: "MVP", h: "CollectionPoint | GET /collection-points | → Page | التوثيق للمخوّل | مشغّل",
    cols: ["الاسم", "المنطقة", "الساعات", "السعة", "الحالة", "التوثيق"],
    rows: [["مركز الأمل · باب الزوار", "الجزائر العاصمة", "9:00–17:00", "2000", "نشطة|ok", "موثّقة|ok"], ["مخزن الحي الشرقي", "وهران", "10:00–16:00", "800", "مغلقة مؤقتاً|warn", "موثّقة|ok"], ["نقطة سطيف المؤقتة", "سطيف", "—", "—", "نشطة|ok", "غير موثّقة|mute"]],
    act: { l: "نقطة جمع جديدة", to: "S12" },
  }),
  F("S12", "نقطة جمع", {
    role: "aso", rt: "/collection-points/new", c: "ok", ph: "MVP",
    h: "CollectionPoint | POST/PATCH /collection-points | {name, organization_id, region_id, public_address≤2000, handling_instructions≤2000, operating_hours≤255, max_capacity_units≥0, status} → CollectionPointRead | — | مدير",
    fields: [{ l: "الاسم", t: "text", req: 1 }, { l: "المنطقة", t: "select", o: REG, req: 1 }, { l: "العنوان العام", t: "text", h: "عنوان نقطة خدمة عامة وليس عنوان تسليم خاصاً." }, { l: "تعليمات التسليم", t: "area" }, { l: "ساعات العمل", t: "text" }, { l: "السعة القصوى", t: "number" }, { l: "الحالة", t: "select", o: ["نشطة", "مغلقة مؤقتاً", "مغلقة"] }],
    submit: { l: "حفظ", ok: "حُفظت النقطة", to: "S11" },
  }),
  F("S13", "تسجيل استلام", {
    role: "aso", rt: "/receipts/new", c: "ok", ph: "MVP",
    h: "Receipt, Lot | GET /collection-points/{id}/drop-offs/{ref}, POST /stock/receipts | {collection_point_id, pledge_group_id?, handoff_reference, item_id, received_quantity>0, batch_code, condition, expiry_date?} → ReceiptRead | handoff_reference فريد لكل تسليم | موظف نقطة",
    fields: [
      { l: "نقطة الجمع", t: "select", o: ["مركز الأمل · باب الزوار"], req: 1 },
      { l: "مرجع الإسقاط", t: "ltr", ph: "DR-7K2M9Q", req: 1, h: "يجلب التعهد: بطانيات · المتعهَّد به 60 · المستلم 0." },
      { l: "الكمية المستلمة فعلياً", t: "number", req: 1 },
      { l: "حالة المادة", t: "select", o: ["جيد", "جديد", "مقبول", "تالف"] },
      { l: "رمز الدفعة", t: "ltr", ph: "BT-117", req: 1 },
      { l: "مرجع التسليم", t: "ltr", ph: "HO-0042", req: 1 },
      { l: "تاريخ الانتهاء", t: "text" },
    ],
    submit: { l: "تسجيل الاستلام", ok: "سُجّل استلام 50 قطعة. المتبقي من التعهد 10.", to: "S08", adv: 2 },
  }),
  F("S14", "تسوية مخزون", {
    role: "aso", rt: "/stock/adjust", c: "ok", ph: "MVP", h: "LotBalance | POST /stock/adjustments | {lot_balance_id, quantity_delta≠0, reason 1..2000} → LotBalanceRead | لا رصيد سالب ولا أقل من المحجوز | مدير مخزون",
    fields: [{ l: "الدفعة والموقع", t: "select", o: ["BT-117 · مستودع الجزائر", "WT-034 · مستودع الجزائر"], req: 1 }, { l: "التغيير (+/−)", t: "number", req: 1 }, { l: "السبب", t: "area", req: 1 }],
    submit: { l: "حفظ التسوية", ok: "سُجّلت التسوية", to: "S08" },
  }),
  T("S15", "البعثات", {
    role: "aso", rt: "/missions", c: "ok", ph: "MVP", h: "Mission | GET /missions?mission_status&mission_type | → Page<MissionRead> | — | مشغّل/منسّق",
    cols: ["البعثة", "النوع", "الحالة", "الموعد النهائي", "الفريق"], fcol: 2, filt: ["مفتوحة", "قيد التنفيذ", "مكتملة"],
    rows: [["توزيع البطانيات · الجزائر العاصمة", "سلع", "قيد التنفيذ|ok", "11 ديسمبر · 18:00", "2"], ["إسعاف حي باب الزوار", "خدمة", "مفتوحة|info", "—", "0"], ["توزيع المياه · وهران", "سلع", "مكتملة|mute", "10 ديسمبر", "3"]],
    rowTo: "S17", act: { l: "بعثة جديدة", to: "S16" },
  }),
  F("S16", "بعثة جديدة", {
    role: "aso", rt: "/missions/new", c: "ok", ph: "MVP",
    h: "Mission | POST /missions | {incident_id, organization_id, region_id, title, mission_type, emergency_service_scope?, deadline_at?, description?} → MissionRead | بعثة خدمة تتطلب نطاقاً | مالك البعثة",
    fields: [{ l: "الحادثة", t: "select", o: ["فيضانات الجزائر العاصمة"], req: 1 }, { l: "العنوان", t: "text", req: 1 }, { l: "النوع", t: "select", o: ["سلع", "إنقاذ", "طبية", "تقييم", "خدمة"], req: 1 }, { l: "نطاق الخدمة", t: "text", h: "لبعثات الخدمة فقط." }, { l: "الموعد النهائي", t: "text" }, { l: "الوصف", t: "area" }],
    submit: { l: "إنشاء البعثة", ok: "أُنشئت البعثة", to: "S15" },
  }),
  F("S24", "تخصيص مخزون لبعثة", {
    role: "aso", rt: "/missions/:id/allocate", c: "ok", ph: "MVP",
    h: "Allocation | POST /missions/{id}/allocations | {need_id, lot_balance_id, quantity>0} → AllocationRead | الكمية ≤ المتاح و≤ غير المغطّى؛ الدفعة صالحة | مالك البعثة",
    fields: [{ l: "الاحتياج", t: "select", o: ["بطانيات · المطلوب 100"], req: 1 }, { l: "الدفعة المتاحة", t: "select", o: ["BT-117 · مستودع الجزائر (متاح 110)"], req: 1 }, { l: "الكمية", t: "number", req: 1 }],
    submit: { l: "حجز المخزون", ok: "حُجز المخزون للبعثة", to: "S17", adv: 1 },
  }),
  F("S26", "عرض إسناد على متطوع", {
    role: "aso", rt: "/missions/:id/assign", c: "ok", ph: "MVP",
    h: "Assignment | POST /missions/{id}/assignments | {user_id, role_in_mission?, notes?} → AssignmentRead | المتطوع من المرشّحين المؤهلين والمتاحين | مالك البعثة",
    fields: [{ l: "المتطوع", t: "select", o: ["كريم مداني"], req: 1 }, { l: "الدور في البعثة", t: "text" }, { l: "ملاحظات", t: "area" }],
    submit: { l: "إرسال العرض", ok: "أُرسل العرض إلى المتطوع", to: "S17", adv: 2 },
  }),
  { id: "S17", t: "تفاصيل البعثة", type: "mission", role: "aso", rt: "/missions/:id", c: "ok", ph: "MVP", h: "Mission, Allocation, Assignment | GET /missions/{id}, /allocations, /assignments, /candidates; POST /missions/{id}/allocations, /assignments, /actions | → MissionRead + قوائم | الرصيد المتاح والاحتياج غير المغطّى | مالك البعثة" },
  T("S18", "المرشّحون من المتطوعين", {
    role: "aso", rt: "/missions/:id/candidates", c: "ok", ph: "MVP",
    h: "VolunteerAvailability, Qualification | GET /missions/{id}/candidates | → [{user_id, availability_status, approx_region_id, refreshed_at, verified_qualification_count}] | يُرتَّب بعد التحقق من الدور والمؤهل والتوفر | مشغّل",
    cols: ["المتطوع", "التوفّر", "المنطقة التقريبية", "مؤهلات موثّقة", "آخر تحديث"],
    rows: [["كريم مداني", "متاح|ok", "الجزائر العاصمة", "2", "منذ ساعة"], ["ليلى بن عمر", "متاح|ok", "الجزائر العاصمة", "1", "منذ 3 ساعات|warn"], ["نور الدين حداد", "منتشر|mute", "وهران", "3", "أمس|warn"]],
    act: { l: "عرض إسناد", to: "S17", live: "S26" }, note: "لا يُعرض سبب الأهلية بنص من الخلفية.",
  }),
  T("S19", "تسليمات بانتظار التأكيد", {
    role: "aso", rt: "/deliveries", c: "ok", ph: "MVP", h: "Delivery | GET /deliveries?review_status=reported | → Page<DeliveryRead> | — | مؤكِّد مخوّل",
    cols: ["البعثة", "مرجع التسليم", "المُبلَّغ", "المُبلِّغ", "الحالة"], fcol: 4, filt: ["مُبلَّغ", "مؤكَّد", "مرفوض"],
    rows: [["توزيع البطانيات", "HO-0042|ltr", "90", "كريم مداني", "مُبلَّغ|warn"], ["توزيع المياه · وهران", "HO-0038|ltr", "300", "نور الدين حداد", "مؤكَّد|ok"]],
    rowTo: "S20",
  }),
  { id: "S20", t: "تأكيد التسليم", type: "delivery", role: "aso", rt: "/deliveries/:id", c: "ok", ph: "MVP", h: "Delivery, DeliveryLine | POST /deliveries/{id}/review | {expected_version, review_status: verified|rejected, lines:[{allocation_id, quantity}], reason} → DeliveryRead | المؤكَّد ≤ المُرسَل | مؤكِّد غير المُبلِّغ" },
  T("S21", "التحويلات", {
    role: "aso", rt: "/transfers", c: "ok", ph: "Later", h: "Transfer | GET /transfers | → Page<TransferRead> | — | مشغّل المصدر أو الوجهة",
    cols: ["من", "إلى", "البنود", "الحالة", "آخر إجراء"],
    rows: [["جمعية الأمل · الجزائر", "جمعية النور · وهران", "بطانيات 60", "مُرسَل|info", "10:30"], ["جمعية الأمل · الجزائر", "جمعية الأمل · قسنطينة", "مياه 100", "مقترح|mute", "أمس"], ["جمعية النور · سطيف", "جمعية الأمل · الجزائر", "أغذية 40", "فرق|warn", "أمس"]],
    rowTo: "S23", act: { l: "تحويل جديد", to: "S22" },
  }),
  F("S22", "تحويل جديد", {
    role: "aso", rt: "/transfers/new", c: "ok", ph: "Later", h: "Transfer | POST /transfers | {destination_location_id, reason?, lines:[{source_lot_balance_id, quantity}] 1..50} → TransferRead | الكمية ≤ المتاح | مقترح",
    fields: [{ l: "موقع الوجهة", t: "select", o: ["مخزن وهران · جمعية النور"], req: 1 }, { l: "البند", t: "select", o: ["BT-117 · بطانيات · متاح 110"], req: 1 }, { l: "الكمية", t: "number", req: 1 }, { l: "السبب", t: "area" }],
    submit: { l: "اقتراح التحويل", ok: "أُرسل الاقتراح", to: "S21" },
  }),
  D("S23", "تفاصيل التحويل", {
    role: "aso", rt: "/transfers/:id", c: "ok", ph: "Later",
    h: "Transfer, TransferLine | POST /transfers/{id}/actions | {action: accept|reserve|dispatch|receive|reconcile|cancel, expected_version, side, lines?, reason?} → TransferRead | المصدر يصرف والوجهة تستلم | حسب الجانب",
    kv: [["الحالة", "مُرسَل|info"], ["من", "مستودع الجزائر"], ["إلى", "مخزن وهران"], ["أُرسل", "11 ديسمبر · 10:30"]],
    secs: [{ type: "table", t: "البنود", cols: ["المادة", "المطلوب", "المحجوز", "المُرسَل", "المستلم", "الفرق"], rows: [["بطانيات", "60", "60", "60", "—", "—"]] }],
    acts: [
      { l: "تسجيل الاستلام", k: "p", dlg: { t: "استلام التحويل", b: "أدخل الكمية المستلمة فعلاً. أي فرق يوضع بعهدة مُعلَّقة حتى تسويته.", ok: "تأكيد الاستلام", msg: "سُجّل الاستلام", qty: 1 } },
      { l: "إلغاء", k: "d", dlg: { t: "إلغاء التحويل؟", b: "يمكن الإلغاء قبل الإرسال فقط.", ok: "إلغاء التحويل", msg: "أُلغي التحويل", danger: 1 } },
    ],
  }),

  F("V01", "ملفي وتوفّري", {
    role: "vol", rt: "/me/availability", c: "ok", ph: "MVP",
    h: "VolunteerAvailability | PUT /volunteers/{user_id}/availability | {availability_status, approx_region_id?, work_area_label?, has_transport, access_constraints?, notes?} → AvailabilityRead | — | المتطوع",
    fields: [{ l: "التوفّر", t: "select", o: ["متاح", "منتشر", "غير متاح"], req: 1 }, { l: "المنطقة التقريبية", t: "select", o: REG }, { l: "منطقة العمل", t: "text" }, { l: "لديّ وسيلة نقل", t: "check" }, { l: "قيود الوصول", t: "area" }],
    submit: { l: "حفظ التوفّر", ok: "حُدّث توفّرك", to: "V02" },
    secs: [{ type: "table", t: "مؤهلاتي", cols: ["المهارة", "الجهة المانحة", "صالحة حتى", "التوثيق"], rows: [["إسعافات أولية", "الهلال الأحمر", "2027", "موثّق|ok"], ["رخصة قيادة", "وزارة النقل", "2029", "قيد المراجعة|info"]] }],
    note: "لا يوثّق المتطوع مؤهلاته بنفسه. التوثيق لمخوّل.",
  }),
  T("V02", "عروض المهام", {
    role: "vol", rt: "/tasks", c: "ok", ph: "MVP", h: "Assignment | GET /assignments?user_id&assignment_status | → Page<AssignmentRead> | — | المتطوع",
    cols: ["البعثة", "الدور", "الموعد", "الحالة"], fcol: 3, filt: ["معروض", "مقبول", "مكتمل"],
    rows: [["توزيع البطانيات · الجزائر العاصمة", "سائق وموزّع", "اليوم 18:00", "معروض|warn"], ["توزيع المياه · وهران", "موزّع", "10 ديسمبر", "مكتمل|mute"]],
    rowTo: "V03",
  }),
  D("V03", "تفاصيل المهمة", {
    role: "vol", rt: "/tasks/:id", c: "ok", ph: "MVP",
    h: "Assignment, Mission | GET /assignments/{id}, POST /assignments/{id}/respond | {expected_version, status: accepted|declined, notes?} → AssignmentRead | تُعاد بوابات المؤهل والتوفر | المتطوع المُسنَد",
    kv: [["البعثة", "توزيع البطانيات · الجزائر العاصمة"], ["الدور", "سائق وموزّع"], ["الموعد", "اليوم 18:00"], ["الكمية", "90 بطانية"], ["الأهلية", "مؤهَّل · آخر تحديث توفّر قبل ساعة|ok"]],
    secs: [{ type: "text", t: "متطلبات الإكمال", b: "تسليم الكمية عند نقطة التوزيع وتسجيل مرجع التسليم. الدليل البديل مقبول: مذكّرة تسليم موقّعة، دون صورة." }],
    acts: [
      { l: "قبول المهمة", k: "p", dlg: { t: "قبول المهمة؟", b: "سيعيد الخادم التحقق من مؤهلاتك وتوفّرك عند القبول.", ok: "قبول", msg: "تم قبول المهمة", adv: 3, to: "V04" } },
      { l: "رفض", k: "s", dlg: { t: "رفض المهمة", b: "يمكنك إضافة ملاحظة.", ok: "رفض", msg: "سُجّل رفضك", reason: 1 } },
    ],
  }),
  F("V04", "تقرير التسليم", {
    role: "vol", rt: "/tasks/:id/delivery", c: "ok", ph: "MVP",
    h: "Delivery | POST /missions/{id}/deliveries | {assignment_id, client_observation_id, handoff_reference, evidence_type, evidence_ref?, lines:[{allocation_id, reported_quantity>0}]} → DeliveryRead | client_observation_id يحمي من التكرار | المتطوع المُسنَد",
    fields: [
      { l: "مرجع التسليم", t: "ltr", ph: "HO-0042", req: 1 },
      { l: "الكمية المسلَّمة", t: "number", req: 1, h: "من التخصيص: بطانيات · 90 مرسَلة." },
      { l: "نوع الدليل", t: "select", o: ["مذكّرة تسليم موقّعة", "شهادة مستلم", "رقم إيصال"], req: 1 },
      { l: "مرجع الدليل", t: "ltr" },
      { l: "وقت التسليم", t: "text", ph: "11 ديسمبر · 16:40" },
    ],
    submit: { l: "إرسال التقرير", ok: "تم الإبلاغ عن التسليم، بانتظار التحقق", to: "V05", adv: 4 },
  }),
  T("V05", "سجل التسليم", {
    role: "vol", rt: "/tasks/history", c: "ok", ph: "MVP", h: "Delivery | GET /deliveries?mission_id | → Page<DeliveryRead> | — | المتطوع",
    cols: ["البعثة", "المرجع", "المُبلَّغ", "المؤكَّد", "الحالة"],
    rows: [["توزيع البطانيات", "HO-0042|ltr", "90", "—", "مُبلَّغ|warn"], ["توزيع المياه · وهران", "HO-0038|ltr", "300", "300", "مؤكَّد|ok"]],
    note: "التسليم المُبلَّغ يبقى بانتظار التحقق حتى يؤكده مخوّل.",
  }),

  H("C01", "العمليات", {
    role: "crd", rt: "/operations", c: "plan", ph: "MVP",
    h: "SOSRequest, Conflict, Need, Mission | GET /offline/sos-requests, /conflicts, /needs, /missions | لا /operations؛ تُركَّب الصفحات | — | منسّق بنطاق",
    blocks: [
      { t: "نداءات مفتوحة", to: "C03", rows: [["نداء 7f3a…c1 · الجزائر العاصمة", "14:20", "info", "C04"], ["نداء 02be…9d · وهران", "13:50", "warn", "C04"]] },
      { t: "تعارضات", to: "C08", rows: [["ادعاءان محليان متنافسان", "14:35", "err", "C09"]] },
      { t: "احتياجات غير موثّقة", to: "S05", rows: [["مياه · الجزائر العاصمة", "—", "info", "S06"]] },
      { t: "مناطق دون تقييم", to: "R04", rows: [["سطيف · غير معروف", "—", "mute", "R04"]] },
    ],
    note: "النطاق الزمني: آخر 24 ساعة. المقام: النداءات المرفوعة عبر بوابات مسجّلة فقط.",
  }),
  T("C02", "الحوادث", {
    role: "crd", rt: "/incidents", c: "ok", ph: "MVP", h: "Incident | GET /incidents | → Page<IncidentRead> | — | منسّق",
    cols: ["الحادثة", "المنطقة", "الشدّة", "الحالة", "بدأت"],
    rows: [["فيضانات الجزائر العاصمة", "الجزائر العاصمة", "عالية|warn", "نشطة|ok", "9 ديسمبر"], ["زلزال سطيف", "سطيف", "متوسطة|info", "قيد المتابعة|info", "2 ديسمبر"]],
    rowTo: "S04",
  }),
  T("C03", "نداءات الاستغاثة", {
    role: "crd", rt: "/sos", c: "ok", ph: "MVP", h: "SOSRequest | GET /offline/sos-requests?lifecycle_status&region_id | → Page<SOSRequestRead> | لا محتوى مفكوك | منسّق",
    cols: ["النداء", "المنطقة", "الدورة", "آخر حدث", "المراجعة"], fcol: 2, filt: ["مفتوح", "تم تولّيه", "قيد التنفيذ"],
    rows: [["7f3a…c1|ltr", "الجزائر العاصمة", "مفتوح|info", "14:20", "1"], ["02be…9d|ltr", "وهران", "تم تولّيه|warn", "13:50", "2"], ["c4d1…77|ltr", "سطيف", "تم الحل|ok", "أمس", "1"]],
    rowTo: "C04",
  }),
  D("C04", "تفاصيل النداء", {
    role: "crd", rt: "/sos/:id", c: "ok", ph: "MVP",
    h: "SOSRequest, MessageEvent, StatusIntent | GET /offline/sos-requests/{id}, /events, /status-intents | → قراءة | الحالة النهائية بتوقيع المنصة فقط | منسّق",
    kv: [["المعرّف", "7f3a…c1|ltr"], ["الدورة", "مفتوح|info"], ["المنطقة", "الجزائر العاصمة"], ["أول إصدار", "14:05"], ["آخر حدث", "14:35"]],
    secs: [
      { type: "steps", t: "الخط الزمني ومصدر كل حدث", items: [["14:05 · أُنشئ على هاتف المصدر · محفوظ محلياً", 1], ["14:20 · نُسخ إلى هاتف مرحِّل · دليل نقل فقط", 1], ["14:28 · استلمته البوابة · إيصال نقل", 1], ["14:31 · استلمته المنصة · إيصال منصة", 1], ["14:35 · فريق إنقاذ أبلغ عن تولٍّ محلي · دليل مؤقت، لا إغلاق", 0]] },
      { type: "table", t: "الحالات الصادرة", cols: ["الموضع", "الحالة", "التوقيع"], rows: [["1", "استلمته المنصة", "موقّع|ok"], ["2", "قبله فريق استجابة", "بانتظار التوقيع|warn"]] },
    ],
    acts: [{ l: "مراجعة الأدلة", k: "p", to: "C07" }, { l: "تأكيد نتيجة الخدمة", k: "s", to: "C10" }],
  }),
  T("C05", "دفعات المزامنة", {
    role: "crd", rt: "/sync-batches", c: "ok", ph: "MVP", h: "SyncBatch | GET /offline/sync-batches?gateway_device_id | → Page<SyncBatchRead> | — | منسّق",
    cols: ["الدفعة", "البوابة", "العناصر", "مقبول", "مكرر", "تعارض", "وقت الرفع"],
    rows: [["b91c…|ltr", "بوابة-ج1", "12", "10", "2", "0", "14:28"], ["a07e…|ltr", "بوابة-ج2", "6", "4", "1", "1", "13:10"]],
    rowTo: "C06",
  }),
  D("C06", "تفاصيل دفعة", {
    role: "crd", rt: "/sync-batches/:id", c: "ok", ph: "MVP", h: "SyncBatchItem | GET /offline/sync-batches/{id} | → items[{item_index, message_event_id, disposition, rejection_code}] | — | منسّق",
    kv: [["الدفعة", "a07e…|ltr"], ["البوابة", "بوابة-ج2"], ["رُفعت", "13:10"], ["العناصر", "6"]],
    secs: [{ type: "table", t: "نتائج العناصر", cols: ["#", "المعرّف", "المعالجة", "رمز الرفض"], rows: [["0", "e12a…|ltr", "مقبول|ok", "—"], ["1", "e12a…|ltr", "مكرّر|mute", "—"], ["2", "5b09…|ltr", "تعارض|err", "—"], ["3", "77c0…|ltr", "مرفوض|warn", "signature|ltr"]] }],
  }),
  T("C07", "أدلة الإنقاذ", {
    role: "crd", rt: "/rescue-evidence", c: "ok", ph: "MVP",
    h: "RescueEvidence | GET /offline/rescue-evidence, POST /offline/rescue-evidence/{id}/review | {review_status: verified|rejected} | الرفع من الجهاز غير منفّذ | مراجع",
    cols: ["النداء", "نوع الدليل", "الملاحظة", "الجهاز", "الحالة"], fcol: 4, filt: ["مُبلَّغ", "موثّق", "مرفوض"],
    rows: [["7f3a…c1|ltr", "تولّي", "وصل الفريق إلى الموقع", "إنقاذ-ج", "مُبلَّغ|warn"], ["7f3a…c1|ltr", "نتيجة", "تم الإخلاء", "إنقاذ-ج", "مُبلَّغ|warn"]],
    act: { l: "مراجعة الدليل الأول", dlg: { t: "مراجعة دليل الإنقاذ", b: "الدليل المحلي مؤقت. التوثيق لا يُغلق النداء ولا يغيّر المخزون.", ok: "حفظ", msg: "سُجّلت المراجعة", opts: ["توثيق", "رفض"] } },
  }),
  T("C08", "التعارضات", {
    role: "crd", rt: "/conflicts", c: "ok", ph: "MVP", h: "Conflict | GET /conflicts?resolution_status&conflict_type | → Page<ConflictRead> | — | مراجع",
    cols: ["النوع", "النداء", "الحالة", "اكتُشف"],
    rows: [["ادعاءات محلية متنافسة", "7f3a…c1|ltr", "مفتوح|err", "14:35"], ["تضارب مراجعات", "02be…9d|ltr", "قيد المراجعة|warn", "12:10"]],
    rowTo: "C09",
  }),
  D("C09", "قرار تعارض", {
    role: "crd", rt: "/conflicts/:id", c: "ok", ph: "MVP", h: "Conflict | POST /conflicts/{id}/decisions | {resolution_status≠open, resolution_notes 1..5000} → ConflictRead | الملاحظات مطلوبة | مراجع",
    kv: [["النوع", "ادعاءات محلية متنافسة"], ["الحالة", "مفتوح|err"], ["النداء", "7f3a…c1|ltr"]],
    secs: [
      { type: "table", t: "الطرفان بمصدرهما", cols: ["الادعاء", "المصدر", "وقت الاستلام"], rows: [["فريق إنقاذ ج تولّى الطلب", "جهاز إنقاذ-ج · محلي", "14:35"], ["فريق استجابة تولّى الطلب", "المنصة · قرار موقّع", "14:31"]] },
      { type: "text", t: "لا يُحذف أي طرف", b: "يبقى كل ادعاء كدليل. المسؤولية تُسنَد بقرار المراجع." },
    ],
    acts: [{ l: "تسجيل القرار", k: "p", dlg: { t: "قرار التعارض", b: "اكتب ملاحظات القرار.", ok: "حفظ القرار", msg: "سُجّل القرار", opts: ["الاحتفاظ بالطرفين", "ربط", "تأكيد", "رفض", "حلّ"], reason: 1, to: "C10" } }],
  }),
  F("C10", "تأكيد نتيجة الخدمة", {
    role: "crd", rt: "/outcomes/new", c: "ok", ph: "MVP",
    h: "ServiceOutcome | POST /incidents/{id}/outcome, POST /service-outcomes/{id}/review | {sos_request_id?, mission_id?, evidence_type, evidence_ref?, reason?} → ServiceOutcomeRead | مؤكِّد مؤهّل، وإغلاق المنصة هو السلطة | مؤكِّد",
    fields: [{ l: "النداء", t: "select", o: ["7f3a…c1 · الجزائر العاصمة"], req: 1 }, { l: "نوع الدليل", t: "select", o: ["تقرير ميداني موقّع", "شهادة مستلم"], req: 1 }, { l: "مرجع الدليل", t: "ltr" }, { l: "السبب", t: "area" }],
    submit: { l: "تسجيل النتيجة", ok: "سُجّلت النتيجة وتنتظر المراجعة. يُغلق النداء بتوقيع المنصة بعد الاعتماد.", to: "C03" },
    warn: "دليل الإنقاذ المحلي لا يغلق النداء. الإغلاق قرار موقّع من المنصة.",
  }),
  T("C11", "الملاحظات", {
    role: "crd", rt: "/feedback", c: "ok", ph: "Later", h: "Feedback | GET /feedback?incident_id&mission_id | → Page<FeedbackRead> (بلا النص) | — | منسّق",
    cols: ["الحادثة", "البعثة", "التسليم", "الوقت"], rows: [["فيضانات الجزائر العاصمة", "توزيع البطانيات", "HO-0042|ltr", "14:50"]],
    note: "نص الملاحظة محمي ولا يعيده المسار الحالي.",
  }),

  T("D01", "المستخدمون", {
    role: "adm", rt: "/admin/users", c: "ok", ph: "MVP", h: "User | GET /users?is_active, PATCH /users/{id} | → Page<UserRead> | — | مدير",
    cols: ["الاسم", "البريد", "الحالة", "التوثيق", "آخر دخول"],
    rows: [["سارة بن يوسف", "sara@amal.example|ltr", "نشط|ok", "موثّق|ok", "14:00"], ["كريم مداني", "karim@amal.example|ltr", "نشط|ok", "موثّق|ok", "13:20"], ["ليلى بن عمر", "leila@nour.example|ltr", "موقوف|warn", "موثّق|ok", "أمس"]],
    rowTo: "D02",
  }),
  D("D02", "تفاصيل المستخدم", {
    role: "adm", rt: "/admin/users/:id", c: "ok", ph: "MVP", h: "User, UserRole, Membership | GET/PATCH /users/{id}, GET/POST/DELETE /users/{id}/roles | {expected_version, phone?, full_name?, is_active?} | — | مدير",
    kv: [["الاسم", "سارة بن يوسف"], ["البريد", "sara@amal.example|ltr"], ["الحالة", "نشط|ok"], ["آخر دخول", "14:00"]],
    secs: [{ type: "table", t: "العضويات", cols: ["المنظمة", "المنطقة", "الدور", "الحالة"], rows: [["جمعية الأمل", "الجزائر العاصمة", "مراسل", "نشط|ok"]] }],
    acts: [{ l: "إيقاف الحساب", k: "d", dlg: { t: "إيقاف الحساب؟", b: "لن يتمكن المستخدم من الدخول. العضويات تبقى مسجّلة.", ok: "إيقاف", msg: "أُوقف الحساب", danger: 1 } }],
  }),
  T("D03", "الدعوات", {
    role: "adm", rt: "/admin/invitations", c: "ok", ph: "MVP", h: "EnrollmentInvitation | GET /enrollment-invitations | → Page | — | مدير",
    cols: ["البريد", "الدور", "المنظمة", "ينتهي", "الحالة"],
    rows: [["new1@amal.example|ltr", "متطوع", "جمعية الأمل", "15 ديسمبر", "نشطة|ok"], ["old@amal.example|ltr", "مراسل", "جمعية الأمل", "8 ديسمبر", "منتهية|mute"], ["used@nour.example|ltr", "مشغّل", "جمعية النور", "—", "مستهلكة|mute"]],
    act: { l: "دعوة جديدة", to: "D04" },
  }),
  F("D04", "دعوة جديدة", {
    role: "adm", rt: "/admin/invitations/new", c: "ok", ph: "MVP",
    h: "EnrollmentInvitation | POST /enrollment-invitations | {organization_id, region_id?, email, approved_org_role, expires_at} → EnrollmentInvitationCreated (token مرة واحدة) | expires_at مستقبلي | مدير",
    fields: [{ l: "المنظمة", t: "select", o: ["جمعية الأمل للإغاثة", "جمعية النور الخيرية"], req: 1 }, { l: "المنطقة", t: "select", o: REG }, { l: "البريد", t: "ltr", req: 1 }, { l: "الدور", t: "select", o: ["مراسل", "مقيّم ميداني", "مشغّل", "متطوع", "منسّق"], req: 1 }, { l: "تاريخ الانتهاء", t: "text", req: 1 }],
    submit: { l: "إصدار الدعوة", ok: "أُصدرت الدعوة. الرمز: kQ3x-9TfLm2_vA8d. لن يظهر مرة أخرى.", to: "D03" },
  }),
  T("D05", "الأدوار", {
    role: "adm", rt: "/admin/roles", c: "ok", ph: "Later", h: "Role | GET/POST/PATCH/DELETE /roles | {name 1..64, description≤500} | لا نموذج صلاحيات مرتبط | مدير",
    cols: ["الدور", "الوصف", "المستخدمون"], rows: [["مدير النظام", "إدارة الحسابات والمنظمات", "2"], ["مدقّق", "قراءة سجل التدقيق", "1"]],
    note: "لا ربط بين الدور العام وقائمة صلاحيات في الخلفية الحالية.",
  }),
  T("D06", "المنظمات", {
    role: "adm", rt: "/admin/organizations", c: "ok", ph: "MVP", h: "Organization | GET /organizations, PATCH /organizations/{id} | {expected_version, verification_status?} | — | مدير",
    cols: ["الاسم", "النوع", "التوثيق", "نشطة"],
    rows: [["جمعية الأمل للإغاثة", "منظمة غير حكومية", "موثّقة|ok", "نعم"], ["جمعية النور الخيرية", "مجموعة مجتمعية", "قيد المراجعة|info", "نعم"]],
    act: { l: "منظمة جديدة", to: "D07" },
  }),
  F("D07", "منظمة", {
    role: "adm", rt: "/admin/organizations/new", c: "ok", ph: "MVP",
    h: "Organization | POST /organizations | {name, slug [a-z0-9-], organization_type, contact_email?, contact_phone?, primary_region_id?} → OrganizationRead | slug فريد | مدير",
    fields: [{ l: "الاسم", t: "text", req: 1 }, { l: "المعرّف (slug)", t: "ltr", ph: "amal-relief", req: 1, h: "أحرف لاتينية صغيرة وأرقام وشرطات." }, { l: "النوع", t: "select", o: ["منظمة غير حكومية", "جهة حكومية", "مجموعة مجتمعية", "جهة طبية", "جهة لوجستية"], req: 1 }, { l: "بريد التواصل", t: "ltr" }],
    submit: { l: "حفظ", ok: "حُفظت المنظمة", to: "D06" },
  }),
  T("D08", "العضويات", {
    role: "adm", rt: "/admin/memberships", c: "ok", ph: "MVP", h: "Membership | GET/POST/PATCH /memberships | {user_id, organization_id, region_id, org_role, status} | فريدة لكل مستخدم/منظمة/منطقة/دور | مدير",
    cols: ["المستخدم", "المنظمة", "المنطقة", "الدور", "الحالة"],
    rows: [["سارة بن يوسف", "جمعية الأمل", "الجزائر العاصمة", "مراسل", "نشط|ok"], ["كريم مداني", "جمعية الأمل", "الجزائر العاصمة", "متطوع", "نشط|ok"], ["ليلى بن عمر", "جمعية النور", "وهران", "مشغّل", "موقوف|warn"]],
    act: { l: "إضافة عضوية", to: "D18" },
  }),
  T("D09", "نطاقات الوصول", {
    role: "adm", rt: "/admin/scope-grants", c: "ok", ph: "Later", h: "ScopeGrant | GET /scope-grants, POST /scope-grants, POST /scope-grants/{id}/revoke | {subject_user_id, resource_type, resource_id, permission, expires_at?} | — | مدير",
    cols: ["المستخدم", "المورد", "الصلاحية", "ينتهي", "الحالة"], rows: [["نور الدين حداد", "حادثة · فيضانات الجزائر العاصمة", "قراءة الحالة", "20 ديسمبر", "نشط|ok"]],
    act: { l: "منح صلاحية", to: "D16" }, note: "الاطلاع على تفاصيل الحالة الحساسة يتطلب منحة تشغيلية منفصلة.",
  }),
  T("D10", "الأجهزة", {
    role: "adm", rt: "/admin/devices", c: "ok", ph: "MVP", h: "DeviceIdentity | GET /devices?device_role&is_active | → Page | — | مدير",
    cols: ["الجهاز", "الدور", "المنظمة", "آخر ظهور", "الحالة"],
    rows: [["بوابة-ج1", "بوابة", "جمعية الأمل", "14:28", "نشط|ok"], ["إنقاذ-ج", "إنقاذ", "جمعية الأمل", "14:35", "نشط|ok"], ["بوابة-ج2", "بوابة", "جمعية النور", "أمس", "غير نشط|mute"]],
    rowTo: "D11",
  }),
  D("D11", "تفاصيل الجهاز واعتماداته", {
    role: "adm", rt: "/admin/devices/:id", c: "ok", ph: "MVP", h: "DeviceIdentity, DeviceCredential | GET /devices/{id}/credentials, POST /device-credentials/{id}/revoke | {revocation_reason 1..255} | — | مدير",
    kv: [["الجهاز", "بوابة-ج1"], ["الدور", "بوابة"], ["المنظمة", "جمعية الأمل"], ["الحالة", "نشط|ok"]],
    secs: [{ type: "table", t: "الاعتمادات", cols: ["المعرّف", "الغرض", "صالح حتى", "الإمكانات", "الحالة"], rows: [["a41f…09|ltr", "توقيع", "1 يناير 2027", "نقل", "نشط|ok"], ["c2d8…71|ltr", "تشفير", "1 يناير 2027", "فك تشفير الإنقاذ", "نشط|ok"]] }],
    acts: [
      { l: "اعتماد جديد", k: "p", to: "D12" },
      { l: "سحب اعتماد", k: "d", dlg: { t: "سحب الاعتماد؟", b: "يسري السحب عند اتصال الجهاز وتحديث الدليل. اكتب السبب.", ok: "سحب", msg: "سُحب الاعتماد", danger: 1, reason: 1 } },
    ],
  }),
  F("D12", "اعتماد جهاز جديد", {
    role: "adm", rt: "/admin/devices/:id/credentials/new", c: "ok", ph: "MVP",
    h: "DeviceCredential | POST /devices/{id}/credentials | {key_id hex32, purpose, algorithm, public_key_bytes base64url 32B, allowed_actions[], can_transport_relay, can_decrypt_rescue, directory_version, valid_from, valid_until} | valid_until بعد valid_from | مدير",
    fields: [{ l: "معرّف المفتاح", t: "ltr", ph: "a41f09…", req: 1 }, { l: "الغرض", t: "select", o: ["توقيع", "تشفير"], req: 1 }, { l: "المفتاح العام", t: "ltr", req: 1 }, { l: "صالح من", t: "text", req: 1 }, { l: "صالح حتى", t: "text", req: 1 }],
    submit: { l: "حفظ", ok: "حُفظ الاعتماد", to: "D11" },
  }),
  D("C12", "دليل إنقاذ محلي", {
    role: "crd", rt: "/rescue-evidence/:id", c: "ok", ph: "MVP", h: "RescueEvidence | GET /offline/rescue-evidence (لا GET لسجل واحد)، POST /offline/rescue-evidence/{id}/review | {review_status: verified|rejected} | الدليل المحلي مؤقت | مراجع",
    kv: [["النداء", "7f3a…c1|ltr"], ["النوع", "تولّي"], ["الحالة", "مُبلَّغ|warn"]], secs: [{ type: "text", t: "دليل مؤقت", b: "الدليل المحلي لا يغلق النداء ولا يغيّر المخزون." }],
    acts: [{ l: "مراجعة الدليل", k: "p", dlg: { t: "مراجعة دليل الإنقاذ", b: "التوثيق لا يُغلق النداء.", ok: "حفظ", msg: "سُجّلت المراجعة", opts: ["توثيق", "رفض"] } }],
  }),
  F("D16", "منح نطاق وصول", {
    role: "adm", rt: "/admin/scope-grants/new", c: "ok", ph: "Later",
    h: "ScopeGrant | POST /scope-grants | {subject_user_id, resource_type, resource_id, permission, expires_at?} → ScopeGrantRead | المورد من النوع المختار | مدير",
    fields: [{ l: "المستخدم", t: "select", o: ["ياسين مراسل"], req: 1 }, { l: "نوع المورد", t: "select", o: ["حادثة", "منطقة", "منظمة"], req: 1 }, { l: "المورد", t: "select", o: ["فيضانات الجزائر العاصمة"], req: 1 }, { l: "الصلاحية", t: "ltr", ph: "report.create", req: 1 }, { l: "ينتهي في", t: "date" }],
    submit: { l: "منح", ok: "مُنح النطاق", to: "D09" },
  }),
  D("D17", "نطاق وصول", {
    role: "adm", rt: "/admin/scope-grants/:id", c: "ok", ph: "Later", h: "ScopeGrant | GET /scope-grants/{id}, POST /scope-grants/{id}/revoke | — | السحب فوري | مدير",
    kv: [["المستخدم", "ياسين مراسل"], ["المورد", "incident|ltr"], ["الحالة", "فعّال|ok"]], secs: [{ type: "text", t: "ماذا يعني", b: "نطاق محدود إلى مورد واحد." }],
    acts: [{ l: "سحب النطاق", k: "d", dlg: { t: "سحب نطاق الوصول؟", b: "يفقد المستخدم هذا الوصول فوراً.", ok: "سحب", msg: "سُحب النطاق", danger: 1 } }],
  }),
  F("D18", "إضافة عضوية", {
    role: "adm", rt: "/admin/memberships/new", c: "ok", ph: "MVP",
    h: "Membership | POST /memberships | {user_id, organization_id, region_id, org_role, status} → MembershipRead | فريدة لكل مستخدم/منظمة/منطقة/دور | مدير",
    fields: [{ l: "المستخدم", t: "select", o: ["ياسين مراسل"], req: 1 }, { l: "المنظمة", t: "select", o: ["جمعية الأمل"], req: 1 }, { l: "المنطقة", t: "select", o: ["الجزائر العاصمة"], req: 1 }, { l: "الدور", t: "select", o: ["مراسل", "مشغّل", "متطوع"], req: 1 }],
    submit: { l: "إضافة", ok: "أُضيفت العضوية", to: "D08" },
  }),
  D("D19", "عضوية", {
    role: "adm", rt: "/admin/memberships/:id", c: "ok", ph: "MVP", h: "Membership | GET /memberships/{id}, PATCH /memberships/{id} | {org_role?, status?} | — | مدير",
    kv: [["المستخدم", "ياسين مراسل"], ["الحالة", "نشط|ok"]], secs: [{ type: "text", t: "ملاحظة", b: "تغيير الدور أو الحالة يسري في الطلب التالي." }],
    acts: [{ l: "تغيير الحالة", k: "p", dlg: { t: "تغيير حالة العضوية", b: "اختر الحالة.", ok: "حفظ", msg: "حُدّثت العضوية", opts: ["نشطة", "موقوفة", "ملغاة"] } }],
  }),
  D("D20", "منظمة", {
    role: "adm", rt: "/admin/organizations/:id", c: "ok", ph: "MVP", h: "Organization | GET /organizations/{id}, PATCH /organizations/{id} | {expected_version, verification_status?, is_active?} | — | مدير",
    kv: [["الاسم", "جمعية الأمل للإغاثة"], ["التوثيق", "موثّقة|ok"]], secs: [{ type: "text", t: "أثر التوثيق", b: "المنظمة غير الموثّقة لا تظهر نقاط جمعها للجمهور." }],
    acts: [{ l: "تغيير حالة التوثيق", k: "p", dlg: { t: "حالة توثيق المنظمة", b: "اختر الحالة.", ok: "حفظ", msg: "حُدّثت المنظمة", opts: ["موثّقة", "موقوفة", "مرفوضة"] } }],
  }),
  D("D21", "مؤهل", {
    role: "adm", rt: "/admin/qualifications/:id", c: "ok", ph: "Later", h: "Qualification | GET /qualifications/{id}, PATCH /qualifications/{id} | {verification_status, valid_until?} | التوثيق لمخوّل | مخوّل",
    kv: [["المؤهل", "إسعافات أولية"], ["الحالة", "قيد التحقق|info"]], secs: [{ type: "text", t: "من يوثّق", b: "لا يوثّق المتطوع مؤهلاته بنفسه." }],
    acts: [{ l: "تغيير حالة التوثيق", k: "p", dlg: { t: "توثيق المؤهل", b: "اختر القرار.", ok: "حفظ", msg: "حُدّث المؤهل", opts: ["توثيق", "رفض", "سحب"] } }],
  }),
  D("D13", "الأدلة الموقّعة والسياسات", {
    role: "adm", rt: "/admin/directories", c: "gap", ph: "MVP", h: "— | لا مسارات للدليل الموقّع ولا للسياسات | directory_version أثر وحيد في DeviceCredential | — | مدير",
    secs: [{ type: "text", t: "غير متاح بعد في الخلفية", b: "نشر الدليل الموقّع وضبط نوافذ الصلاحية يتم خارج التطبيق حالياً. أعلى نسخة دليل مستنتجة من الاعتمادات: 3.", gapnote: 1 }],
  }),
  T("D14", "سجل التدقيق", {
    role: "adm", rt: "/admin/audit", c: "ok", ph: "MVP", h: "AuditEvent | GET /audit-events?entity_domain&operation_id | → Page | للقراءة فقط، مراجع بلا تفاصيل حساسة | مدير/مدقّق",
    cols: ["الإجراء", "الكيان", "الفاعل", "الوقت"],
    rows: [["مراجعة بلاغ", "report|ltr", "سارة بن يوسف", "14:30"], ["تسجيل استلام", "receipt|ltr", "أمين بوزيد", "13:55"], ["سحب اعتماد", "device_credential|ltr", "مدير النظام", "أمس"]],
  }),
  T("D15", "المؤهلات", {
    role: "adm", rt: "/admin/qualifications", c: "ok", ph: "Later", h: "Qualification | GET /qualifications?verification_status, PATCH /qualifications/{id} | {valid_until?, verification_status?} | — | مخوّل",
    cols: ["المتطوع", "المهارة", "الجهة", "الحالة"], rows: [["كريم مداني", "رخصة قيادة", "وزارة النقل", "قيد المراجعة|info"], ["ليلى بن عمر", "إسعافات أولية", "الهلال الأحمر", "موثّق|ok"]],
    act: { l: "توثيق الأول", dlg: { t: "توثيق المؤهل", b: "تأكد من الوثيقة الأصلية قبل التوثيق.", ok: "توثيق", msg: "وُثّق المؤهل" } },
  }),

  { id: "M01", t: "فهرس الشاشات ومصفوفة التغطية", type: "index", role: "all", rt: "/_index", c: "ok", ph: "MVP", h: "—" },
  { id: "M02", t: "السيناريوهان", type: "walk", role: "all", rt: "/_walkthroughs", c: "ok", ph: "MVP", h: "—" },
];

export const nav = {
  rep: [["R01", "البلاغات", "description"], ["R02", "بلاغ جديد", "add_circle"], ["R04", "التقييمات", "fact_check"], ["R06", "المستفيدون", "groups"]],
  aso: [["S01", "نظرة عامة", "dashboard"], ["S02", "مراجعة البلاغات", "rule"], ["S05", "الاحتياجات", "list_alt"], ["S08", "المخزون", "inventory_2"], ["S10", "حركات المخزون", "swap_vert"], ["S11", "نقاط الجمع", "pin_drop"], ["S13", "تسجيل استلام", "move_to_inbox"], ["S15", "البعثات", "local_shipping"], ["S19", "التسليمات", "task_alt"], ["S21", "التحويلات", "sync_alt"]],
  vol: [["V01", "ملفي وتوفّري", "person"], ["V02", "عروض المهام", "assignment"], ["V05", "سجل التسليم", "history"]],
  crd: [["C01", "العمليات", "monitoring"], ["C02", "الحوادث", "emergency"], ["C03", "نداءات الاستغاثة", "sos"], ["C05", "دفعات المزامنة", "cloud_sync"], ["C07", "أدلة الإنقاذ", "fact_check"], ["C08", "التعارضات", "warning"], ["S15", "البعثات", "local_shipping"], ["C11", "الملاحظات", "forum"]],
  adm: [["D01", "المستخدمون", "manage_accounts"], ["D03", "الدعوات", "mail"], ["D05", "الأدوار", "badge"], ["D06", "المنظمات", "domain"], ["D08", "العضويات", "group_add"], ["D09", "نطاقات الوصول", "key"], ["D10", "الأجهزة", "devices"], ["D13", "الأدلة والسياسات", "verified_user"], ["D14", "سجل التدقيق", "receipt_long"], ["D15", "المؤهلات", "workspace_premium"]],
};
export const home = { pub: "P01", rep: "R01", aso: "S01", vol: "V02", crd: "C01", adm: "D01" };
export const roles = { pub: "زائر / متبرع", rep: "مراسل / مقيّم", aso: "جمعية (مشغّل)", vol: "متطوع", crd: "منسّق", adm: "مدير النظام" };
export const PUBLIC_IDS = ["P01", "P02", "P03", "P04", "A01", "A02", "A04", "M01", "M02"];
export const byId = Object.fromEntries(screens.map((s) => [s.id, s]));
