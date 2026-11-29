# مصفوفة التتبع والقبول

خط الأساس هو الجدولان 3-1 و3-2، ومصفوفة الملحق أ ص 31. تربط الصفوف معايير القبول بمسارات التنفيذ والأدلة الفعلية. يوضح عمود التحقق حدود ما تغطيه الاختبارات الآلية. توزع المصفوفة الملكية التقنية وتربط حالات الاستخدام في الشكل 4-2 والشاشات في الجدول 4-3 بحزم التنفيذ. يقرأ المسار ابتداءً من `/api/v1`. تشير P إلى `/projects/{project_id}` وA إلى `/alternatives/{alternative_id}`.

الاختصارات في عمود الملفات هي B = `backend/app/`، F = `frontend/src/`، T = `backend/tests/`، E = `frontend/e2e/`. تعكس المسارات التنفيذ الحالي. تشير الإحالات إلى أسماء ملفات الاختبارات في النسخة المسلّمة.

| المتطلب | المكوّن | WBS والتصميم | الملف المسؤول | API | الدليل وحالة التحقق |
| --- | --- | --- | --- | --- | --- |
| FR-01 | C1 C2 C3 C9 | 1.1، 3.5، 3.6، UC-2، S3 | B/schemas/requirements.py، F/pages/Projects.tsx | POST /projects، PATCH P | AT-01. نجح round-trip للأبعاد والمساحة، ورفض الشكل والقيم خارج العقد في `T/test_project_requirements.py`. |
| FR-02 | C1 C2 C3 C9 | 1.1، 3.5، 3.6، UC-2، S3 | B/schemas/requirements.py، F/pages/Projects.tsx | POST /projects، PATCH P | AT-02. نجح حفظ الغرف والطوابق، ورفض تعارض المساحات والطابق خارج النطاق في `T/test_project_requirements.py` و`E/workspace.spec.ts`. |
| FR-03 | C1 C2 C3 C9 | 1.1، 3.5، 3.6، UC-2، S3 | B/schemas/requirements.py، F/pages/Projects.tsx | POST /projects، PATCH P | AT-03. نجح حفظ المبلغ والعملة ورفض الميزانية غير الصالحة في `T/test_project_requirements.py`. |
| FR-04 | C1 C2 C3 C6 | 1.1، 3.3، 3.5، 3.6، UC-2، S3 | B/schemas/projects.py، B/engine/constraints/checks.py | POST /projects، PATCH P، POST P/generate | AT-04. نجح رفض الحد الأدنى المتعارض وفحص القيد المتسق في `T/test_project_requirements.py` و`T/test_evaluation.py`. |
| FR-05 | C1 C2 C4 C5 C6 C9 | 3.1، 3.2، 4.1، UC-3، S3–S4 | B/services/generation.py، B/engine/generation/layout.py، B/engine/optimization/nsga2.py | POST P/generate، GET P/generations/{run_id}، GET P/alternatives | AT-05. نجحت فحوص الهندسة، وتنوع النتائج، وحالات التعذر والسقف والمهلة في `T/test_generation.py` و`T/test_optimization.py` و`E/workspace.spec.ts`. |
| FR-06 | C1 C2 C6 C9 | 1.2، 3.3، 4.3، UC-4، S5 | B/engine/constraints/checks.py، B/api/generation.py | GET A/constraints | AT-06. نجحت حالات القيود الأربع والقياسات في `T/test_evaluation.py`، وتثبيت إصدار القاعدة في `T/test_reports_catalog.py`. الجزء القانوني معلّق. |
| FR-07 | C2 C7 C9 | 1.3، 3.4، UC-5، S4–S6 | B/engine/evaluation/metrics.py | GET A/evaluation | AT-07. نجحت الاختبارات المجمعة للمؤشرات الستة في `T/test_evaluation.py`، وطابقت استجابة API حالة المخزن في `T/test_generation_api.py`. |
| FR-07.1 | C7 | 1.3، 3.4، UC-5 | B/engine/evaluation/metrics.py | GET A/evaluation | AT-07.1. طابقت نسبة الغرف إلى مساحات الطوابق القيم المرجعية في `T/test_evaluation.py`. |
| FR-07.2 | C7 | 1.3، 3.4، UC-5 | B/engine/evaluation/metrics.py | GET A/evaluation | AT-07.2. نجحت مساحة التكلفة والحساب العشري وحالات المعامل والعملات غير المطابقة في `T/test_evaluation.py`. |
| FR-07.3 | C7 | 1.3، 3.4، UC-5 | B/engine/evaluation/metrics.py | GET A/evaluation | AT-07.3. نجح حساب الإضاءة التقريبية بأوزان المساحات وأثر الفتحات في `T/test_evaluation.py`. |
| FR-07.4 | C7 | 1.3، 3.4، UC-5 | B/engine/evaluation/metrics.py | GET A/evaluation | AT-07.4. نجحت حالات الفتحة والبيانات الناقصة مقابل القيمة الصفرية في `T/test_evaluation.py`. |
| FR-07.5 | C7 | 1.3، 3.4، UC-5 | B/engine/evaluation/metrics.py | GET A/evaluation | AT-07.5. طابقت المسافة في شبكة الوصول والتطبيع العينة المرجعية في `T/test_evaluation.py`. |
| FR-07.6 | C6 C7 | 1.3، 3.3، 3.4، UC-4–UC-5، S5–S6 | B/engine/evaluation/metrics.py | GET A/evaluation، GET A/constraints | AT-07.6. نجحت نسبة الفحوص المحسومة والتغطية وحالات عدم التقييم في `T/test_evaluation.py`. |
| FR-08 | C2 C5 C7 | 3.2، 3.4، UC-5، S4 | B/engine/ranking/weighted.py، B/engine/optimization/nsga2.py، F/pages/Alternatives.tsx | POST P/generate، GET P/generations/{run_id} | AT-08. نجح الترتيب الموزون مع منع المخالفات الإلزامية وثبات التعادل في `T/test_evaluation.py`. تحقق `E/workspace.spec.ts` من أول بطاقة وشرح مساهمات الدرجة. |
| FR-09 | C1 C2 | 2.5، 3.6، UC-6، S4–S5 | F/pages/Alternatives.tsx، F/components/FloorPlan.tsx | GET P/alternatives، GET A، GET A/evaluation | AT-09. نجح عرض SVG من البديل المحفوظ، وتزامن العرض والتنقل بين الطوابق في `E/workspace.spec.ts`. |
| FR-10 | C1 C2 C7 | 3.4، 3.6، UC-6، S6 | B/api/generation.py، F/pages/Alternatives.tsx، F/components/ComparisonPlans.tsx | GET P/generations/{run_id} | AT-10. نجحت مقارنة بديلين من دفعة واحدة والفروق ووحداتها في `E/workspace.spec.ts`، ونجح عزل الدفعات المالكة في `T/test_generation_api.py`. |
| FR-11 | C1 C2 C8 C9 | 3.7، UC-7، S7 | B/reports/render.py، F/pages/Alternatives.tsx | POST A/reports، GET A/reports | AT-11. تحقق `T/test_reports_catalog.py` من اعتماد التقرير على اللقطة المحفوظة، وفتح `E/workspace.spec.ts` مسار الملخص. |
| FR-12 | C1 C2 C8 C9 | 3.7، UC-7، S7 | B/api/reports.py، B/reports/render.py | POST A/reports، GET /reports/{report_id}/download | AT-12. نجح استخراج النص العربي والتحقق من سلامة الملف والبصمة وعزل التنزيل في `T/test_reports_catalog.py`، والتنزيل عبر المتصفح في `E/workspace.spec.ts`. |
| FR-13 | C1 C2 C8 | 3.6، 3.7، UC-7، S7 | B/reports/templates/residential.html، F/pages/Alternatives.tsx | GET A/reports، GET /reports/{report_id}/download | AT-13. طابق النص العربي المستخرَج من PDF بعد توحيد المسافات، كما طابق نص واجهة التقرير في اختبار المتصفح. |
| FR-14 | C1 C2 C9 | 2.2، 3.5، UC-8، S2 | B/services/generation.py، B/repositories/projects.py | POST /projects، POST P/generate | AT-14. نجح فحص اللقطة والتقييم وتراجع المعاملة عند فشل ربط الفحوص بعد الكتابة، ثم نجحت إعادة الطلب في `T/test_generation_api.py`. |
| FR-15 | C1 C2 C9 | 3.5، 3.6، UC-8، S2 | B/repositories/projects.py، F/pages/Projects.tsx | GET /projects، GET P، GET P/alternatives | AT-15. نجح تسجيل الدخول بعد الخروج وفتح الدفعة نفسها من السجل في `E/workspace.spec.ts`، واستعادة تفاصيلها في `T/test_generation_api.py`. |
| FR-16 | C1 C2 C9 | 3.5، 3.6، UC-1، S1 | B/api/auth.py، B/auth/credentials.py، F/pages/Auth.tsx | POST /auth/login، GET /auth/me | AT-16. نجح التحقق من الدخول الصحيح ورفض الاعتماد السيئ والجلسة المنتهية في `T/test_accounts_projects.py`. |
| FR-17 | C1 C2 C6 C9 | 1.2، 3.3، 3.5، 4.3، UC-9، S8 | B/api/catalog.py، B/repositories/catalog.py، F/pages/RuleCatalog.tsx | GET/POST /admin/constraints، PATCH/DELETE /admin/constraints/{rule_id} | AT-17. نجاح إنشاء إصدار وتعديله وتعطيله وقراءة السجل في `T/test_reports_catalog.py` و`E/workspace.spec.ts`، مع رفض المستخدم العادي ومنع تفعيل المسودة القانونية. |
| FR-18 | C1 C2 C9 | 3.5، 3.6، UC-10، S8 | B/api/admin.py، B/repositories/accounts.py، F/pages/Admin.tsx | GET/POST /admin/users، PATCH /admin/users/{user_id} | AT-18. نجحت إدارة الحساب وتعطيله وإبطال الجلسة في `T/test_accounts_projects.py` و`E/workspace.spec.ts`. |
| FR-19 | C1 C2 C3 C9 | 3.5، 3.6، UC-11، S9 | B/api/auth.py، B/schemas/accounts.py، F/pages/Auth.tsx | POST /auth/register | AT-19. نجح التسجيل بدور USER ورفض تكرار الاسم وحقن الدور في `T/test_accounts_projects.py` و`E/workspace.spec.ts`. |
| NFR-01 | C2 C4 C5 C6 C7 | 4.2 | B/services/generation.py، benchmarks/generation.py | POST P/generate، GET P/generations/{run_id} | QT-01. نتائج الحالات السكنية وزمن التوليد والاسترجاع موثقة في [تقرير التسليم](DELIVERY.md)، وأمر الإعادة في `benchmarks/generation.py`. المقارنة اليدوية معلّقة. |
| NFR-02 | C1 C2 C9 | 3.5، 4.4 | B/auth/credentials.py، B/repositories/projects.py | مسارات auth والمشاريع والفروع والتقارير والإدارة | QT-02. نجحت فحوص Argon2id وتقييد المصادقة وعزل الحسابات والمشاريع والبدائل والقيود والتقارير في `T/test_accounts_projects.py` و`T/test_generation_api.py` و`T/test_reports_catalog.py`. |
| NFR-03 | C1 | 2.5، 4.4، S1–S9 | F/pages/، F/components/FloorPlan.tsx | مسار التسجيل إلى تنزيل التقرير | QT-03. نجحت رحلة Chromium المتكاملة في `E/workspace.spec.ts`. القياس مع مستخدمين فعليين واعتماد عتبة الزمن معلّقان. |
| NFR-04 | C4 C5 C6 C7 C9 | 3.1–3.4، 4.1 | B/engine/optimization/nsga2.py، B/services/generation.py | POST P/generate، GET P/alternatives | QT-04. نجح ثبات الهندسة وبصماتها والنتائج عند تكرار إعدادات وبذرة التوليد في `T/test_generation.py` و`T/test_optimization.py`. |
| NFR-05 | C2 C6 C7 C9 | 2.3، 3.3، 3.4، 4.4 | B/engine/constraints/checks.py، B/engine/evaluation/metrics.py | POST /admin/constraints، GET A/evaluation | QT-05. نجح إنشاء قيد معاملي وتطبيقه في `T/test_reports_catalog.py`. نجحت إضافة معيار تجريبي واستخدامه في الترتيب داخل نسخة اختبار منفصلة. [تفاصيل التجربة](DELIVERY.md#تجربة-قابلية-التوسعة-والصيانة) |
| NFR-06 | C4 C6 C7 | 2.3، 4.1، 4.4 | B/engine/generation/layout.py، B/engine/evaluation/metrics.py | POST P/generate، GET A/evaluation | QT-06. نجح تعديل القيد وإعادة قراءة نتائج الإصدارات السابقة في `T/test_reports_catalog.py`. نجحت تجربة محدودة لتعديل التطبيع مع توافق اللقطة السابقة. [نطاق التغيير](DELIVERY.md#تجربة-قابلية-التوسعة-والصيانة) |
| NFR-07 | C2 C6 C9 | 1.2، 3.3، 4.3 | B/engine/constraints/checks.py، B/repositories/catalog.py | GET A/constraints | QT-07. نجحت فحوص الحدود والانطباق وتوفر القياسات للقواعد المختبرة في `T/test_evaluation.py`. التحقق من الدقة التنظيمية معلّق إلى توفر النص الرسمي وعينات متوقعة. |

خريطة الأهداف كما يصفها الملحق. OBJ-1 لبعض مخرجات التحليل WBS 1.1–1.4، وOBJ-2 للمحرك (2.3، 3.1–3.4، 4.1–4.2)، وOBJ-3 للواجهة والحسابات والتقارير (2.1–2.2، 2.5، 3.5–3.7)، وOBJ-4 للامتثال (1.2، 3.3، 4.3)، وOBJ-5 للتحقق والتجهيز (4.1–4.4)، وOBJ-6 للتوثيق والمناقشة (5.1–5.4). يضيف الربط التنفيذي UC-7 صراحة للتقارير وفق الشكل 4-2، ويُتتبّع FR-13 تحت OBJ-2 وفق جدول 3-1 وكذلك ضمن رحلة التقرير تحت OBJ-3 وفق الملحق.


## أدلة Phase 2

ينفذ `backend/tests/test_accounts_projects.py` مسارات القبول للحسابات (FR-16 وFR-18 وFR-19). يغطي `backend/tests/test_project_requirements.py` بنود FR-01–04 في API، واختبار التعارض الهندسي الأولي وترحيل المسودة. يختبر أيضًا عناصر NFR-02 المتعلقة بالتجزئة والجلسات والصلاحيات وتقييد الطلبات، واستعادة مسودة مملوكة ضمن أساس FR-14 وFR-15. يختبر `backend/tests/conftest.py` بدء الترحيل من قاعدة فارغة وتكراره. تتبع نتائج القيود والمخططات وتغطية حماية بقية موارد API في مراحلها.

## أدلة Phase 3

يغطي `backend/tests/test_generation.py` الجزء الهندسي من FR-05 وفحوص WBS 3.1 ببناء هندسة قابلة لإعادة القراءة، والتحقق من المساحات والحدود والوصول والاتصال الرأسي، وإرجاع العدد الفعلي عند القصور. يختبر أيضًا عدم تكرار البدائل وثبات النتائج عند تكرار المدخلات والبذرة والإعدادات ضمن هذا الإصدار. تكتمل بقية تغطية FR-05 وNFR-04 مع التحسين وتكامل API.

## أدلة Phase 4

يغطي `backend/tests/test_evaluation.py` حساب FR-07.1 إلى FR-07.6، وترتيب العرض FR-08 بأوزان مدخلة، والجزء الهندسي والقابل للضبط من FR-06. يختبر نتائج القيود عند الحد وعلى جانبيه ويختبر منع تجاوُز قيد إلزامي. ينتظر اكتمال التحقق القانوني FR-06 وNFR-07 قائمة قواعد رسمية معتمدة. اختبارات أمثلة Configurable Rules تختبر هندسة القياس والمنطق، وتعرض نتائجها كأدلة تجريبية.

## أدلة Phase 5

يغطي `backend/tests/test_optimization.py` بحث FR-05 وFR-08، وبذرة NSGA-II، وتفرّد الهندسة والإبلاغ عن القصور، واجتياز الميزانية المرنة والسقف الإلزامي وفق D-04. يغطّي `backend/tests/test_generation_api.py` حفظ دفعة التصميم وإعادة فتحها (FR-14 وFR-15)، وعزلها مع تقييماتها، والتحقق من العمل المستقل عن طلبات الصحة، وحفظ الإصدار وقت بدء البحث. توثق [حالة المشروع](PROJECT_STATUS.md) قياس QT-01 على الحالة المرجعية، وتبقى المقارنة اليدوية واجهة بحثية تحتاج بيانات مرجعية.

## أدلة Phase 6

يتحقق `frontend/e2e/workspace.spec.ts` من تشغيل التسجيل والدخول (FR-16 وFR-19)، وإدخال المتطلبات (FR-01–04)، والتوليد عبر API (FR-05)، وعرض SVG والبدائل والمقارنة (FR-09 وFR-10)، وفتح دفعة محفوظة، والعمليات الإدارية للحسابات (FR-18). يعرض S7 ملخص البديل وتنبيه المراجعة، ويتبع إنشاء PDF وتحرير القواعد Phase 7.

## أدلة Phase 7

يفحص `backend/tests/test_reports_catalog.py` إنشاء التقرير العربي وتنزيله (FR-11–13)، وحماية ملكية البدائل والتقارير، وخدمة القواعد الإدارية (FR-17) وإصداراتها وتطبيقها على الدفعات مع حفظ نتائج الفحص التاريخية. يكمل `frontend/e2e/workspace.spec.ts` تنزيل PDF والعمليات الإدارية من المتصفح.
