# مصفوفة التتبع الأولية

خط الأساس هو الجدولان 3-1 و3-2، ومصفوفة الملحق أ ص 31. تصف الصفوف اختبارات القبول الكاملة. تسجّل أدلة الاختبارات المنفذة حسب المرحلة في سجل الحالة. توزع المصفوفة الملكية التقنية وتربط حالات الاستخدام في الشكل 4-2 والشاشات في الجدول 4-3 بحزم التنفيذ. يقرأ المسار ابتداءً من `/api/v1`. تشير P إلى `/projects/{project_id}` وA إلى `/alternatives/{alternative_id}`.

الاختصارات في عمود الملفات هي B = `backend/app/`، F = `frontend/src/`، T = `backend/tests/`، E = `frontend/e2e/`. مسارات الملفات هنا عقود تنفيذ مقترحة.

| المتطلب | المكوّن | WBS والتصميم | الملف المسؤول | API | اختبار القبول المخطط |
| --- | --- | --- | --- | --- | --- |
| FR-01 | C1 C2 C3 C9 | 1.1، 3.5، 3.6، UC-2، S3 | B/schemas/projects.py، F/pages/Requirements.tsx | POST /projects، PATCH P | AT-01 في T/test_projects.py. يحسب المساحة المترية لأبعاد صحيحة، ويرفض أبعادًا صفرية أو شكلًا خارج النطاق. |
| FR-02 | C1 C2 C3 C9 | 1.1، 3.5، 3.6، UC-2، S3 | B/schemas/projects.py، F/pages/Requirements.tsx | POST /projects، PATCH P | AT-02 في T/test_projects.py. يحفظ أعداد الغرف ومساحاتها لمسألة صالحة ويرفض تجاوز الطوابق أو تعارض المطلوبة مع الدنيا. |
| FR-03 | C1 C2 C3 C9 | 1.1، 3.5، 3.6، UC-2، S3 | B/schemas/projects.py، F/pages/Requirements.tsx | POST /projects، PATCH P | AT-03 في T/test_projects.py. يحفظ الميزانية العشرية وعملتها ويرفض قيمة غير صالحة. |
| FR-04 | C1 C2 C3 C6 | 1.1، 3.3، 3.5، 3.6، UC-2، S3 | B/schemas/projects.py، B/engine/constraints/rules.py | POST /projects، PATCH P، POST P/generate | AT-04 في T/test_projects.py. يتتبع سبب رفض حد أدنى متعارض، ويقبل قيدًا متسقًا ويرسله للتوليد. |
| FR-05 | C1 C2 C4 C5 C6 C9 | 3.1، 3.2، 4.1، UC-3، S3–S4 | B/services/generation.py، B/engine/generation/layout.py، B/engine/optimization/nsga2.py | POST P/generate، GET P/generations/{job_id}، GET P/alternatives | AT-05 في T/test_generation.py. تولّد مسألة مرجعية 5–10 حلول مميزة داخل الحدود، ويُرجع سبب القصور والعدد الحقيقي في الحالة المقيّدة. |
| FR-06 | C1 C2 C6 C9 | 1.2، 3.3، 4.3، UC-4، S5 | B/engine/constraints/rules.py، B/api/alternatives.py | GET A/constraints | AT-06 في T/test_constraints.py. يجري التحقق بقواعد محددة الإصدار ويعرض الحالات الأربع والمقاس والمطلوب والسبب. |
| FR-07 | C2 C7 C9 | 1.3، 3.4، UC-5، S4–S6 | B/engine/evaluation/metrics.py | GET A/evaluation | AT-07 في T/test_metrics.py. تتطابق استجابة التقييم والمخزن وتحتوي كل المؤشرات الستة. |
| FR-07.1 | C7 | 1.3، 3.4، UC-5 | B/engine/evaluation/metrics.py | GET A/evaluation | AT-07.1 في T/test_metrics.py. تطابق مساحة صافية وبصمة معلومتين والحالة الحدية. |
| FR-07.2 | C7 | 1.3، 3.4، UC-5 | B/engine/evaluation/metrics.py | GET A/evaluation | AT-07.2 في T/test_metrics.py. يطابق الحساب العشري المساحة والمعامل والعملة ويبيّن نقص المعامل. |
| FR-07.3 | C7 | 1.3، 3.4، UC-5 | B/engine/evaluation/metrics.py | GET A/evaluation | AT-07.3 في T/test_metrics.py. تعديل فتحة خارجية معلومة يغير مؤشر الإضاءة بالقيمة المعتمدة. |
| FR-07.4 | C7 | 1.3، 3.4، UC-5 | B/engine/evaluation/metrics.py | GET A/evaluation | AT-07.4 في T/test_metrics.py. المؤشر يستجيب لفتحة قابلة للفتح ويبيّن البيانات الناقصة. |
| FR-07.5 | C7 | 1.3، 3.4، UC-5 | B/engine/evaluation/metrics.py | GET A/evaluation | AT-07.5 في T/test_metrics.py. يتوافق الحساب مع شبكة وصول مرجعية وتصنيف الخصوصية. |
| FR-07.6 | C6 C7 | 1.3، 3.3، 3.4، UC-4–UC-5، S5–S6 | B/engine/evaluation/metrics.py | GET A/evaluation، GET A/constraints | AT-07.6 في T/test_metrics.py. يميّز المقام الصفري والقيود غير المفحوصة ويعرض نسبة المطابقة والتغطية. |
| FR-08 | C2 C5 C7 | 3.2، 3.4، UC-5، S4 | B/engine/ranking/rank.py، B/engine/optimization/nsga2.py | GET P/alternatives، GET A/evaluation | AT-08 في T/test_ranking.py. يستبعد مخالفات hard ويشرح ترتيبًا ثابتًا عند التعادل، ويثبت استقلاله عن رتبة Pareto. |
| FR-09 | C1 C2 | 2.5، 3.6، UC-6، S4–S5 | F/pages/Alternatives.tsx، F/components/FloorPlan.tsx | GET P/alternatives، GET A، GET A/evaluation | AT-09 في E/project.spec.ts. يعرض SVG بيانات بديل محفوظ، وتطابق القياسات عند التكبير وتبديل الطابق إن كان معتمدًا. |
| FR-10 | C1 C2 C7 | 3.4، 3.6، UC-6، S6 | B/api/projects.py، F/pages/Comparison.tsx | POST P/compare | AT-10 في E/project.spec.ts. يقارن بديلين مختارين بوحدات واضحة، ويُرفض خلط موارد مشروع آخر. |
| FR-11 | C1 C2 C8 C9 | 3.7، UC-7، S7 | B/reports/render.py، F/pages/Report.tsx | POST A/reports، GET A/reports | AT-11 في T/test_reports.py. يحتوي ملخص البديل والهندسة والمؤشرات والقيود ونقاط القوة والضعف. |
| FR-12 | C1 C2 C8 C9 | 3.7، UC-7، S7 | B/api/reports.py، B/reports/render.py | POST A/reports، GET /reports/{report_id}/download | AT-12 في T/test_reports.py وE/project.spec.ts. ينشأ PDF صالح قابل للفتح بلسان عربي وخط ومخطط ظاهرين. |
| FR-13 | C1 C2 C8 | 3.6، 3.7، UC-7، S7 | B/reports/template.html، F/pages/Report.tsx | GET A/reports، GET /reports/{report_id}/download | AT-13 في T/test_reports.py وE/project.spec.ts. يطابق تنبيه الواجهة وPDF النص الإلزامي. |
| FR-14 | C1 C2 C9 | 2.2، 3.5، UC-8، S2 | B/services/generation.py، B/repositories/projects.py | POST /projects، POST P/generate | AT-14 في T/test_persistence.py. يحفظ كل لقطة ومؤشر ونتيجة ذريًا ويرجع المعاملة عند فشل جزئي. |
| FR-15 | C1 C2 C9 | 3.5، 3.6، UC-8، S2 | B/repositories/projects.py، F/pages/Dashboard.tsx | GET /projects، GET P، GET P/alternatives | AT-15 في T/test_persistence.py وE/project.spec.ts. يعيد فتح بديل بعد جلسة جديدة دون توليد جديد. |
| FR-16 | C1 C2 C9 | 3.5، 3.6، UC-1، S1 | B/api/auth.py، B/auth/security.py، F/pages/Login.tsx | POST /auth/login، GET /auth/me | AT-16 في T/test_auth.py. يميّز اعتمادًا صالحًا وغير صالح ويثبت ربط المشروع بهوية المالك. |
| FR-17 | C1 C2 C6 C9 | 1.2، 3.3، 3.5، 4.3، UC-9، S8 | B/api/admin.py، B/repositories/constraints.py، F/pages/Admin.tsx | GET/POST /admin/constraints، PATCH/DELETE /admin/constraints/{constraint_id} | AT-17 في T/test_admin.py وE/admin.spec.ts. ينشئ الأدمن ويصدر تعديلًا ويعطّل نسخة مع بقاء نتائجها، ويرفض USER. |
| FR-18 | C1 C2 C9 | 3.5، 3.6، UC-10، S8 | B/api/admin.py، B/repositories/users.py، F/pages/Admin.tsx | GET/POST /admin/users، PATCH /admin/users/{user_id} | AT-18 في T/test_admin.py وE/admin.spec.ts. يدير الأدمن حسابًا وفق السياسة، ويمنع دخول المعطّل وإدارة USER. |
| FR-19 | C1 C2 C3 C9 | 3.5، 3.6، UC-11، S9 | B/api/auth.py، B/schemas/auth.py، F/pages/Register.tsx | POST /auth/register | AT-19 في T/test_auth.py وE/project.spec.ts. حساب جديد USER، ورفض بيانات فاسدة/اسم مكرر/دور إداري من التسجيل. |
| NFR-01 | C2 C4 C5 C6 C7 | 4.2 | B/services/generation.py، benchmarks/generation.py | POST P/generate، GET P/generations/{job_id} | QT-01. توقيت العدد المقبول الفعلي تحت شروط موثقة وفق خطة الاختبار. |
| NFR-02 | C1 C2 C9 | 3.5، 4.4 | B/auth/security.py، B/repositories/projects.py | مسارات auth والمشاريع والفروع والتقارير والإدارة | QT-02 في T/test_security.py. تجزئة وتقييد معدل وعزل بحسابين وأدمن على كل سلسلة ملكية. |
| NFR-03 | C1 | 2.5، 4.4، S1–S9 | F/pages/، F/components/FloorPlan.tsx | مسار التسجيل إلى تنزيل التقرير | QT-03 في E/project.spec.ts ومحضر اختبار بشري. نجاح مستقل وزمن ضمن العتبات المعتمدة. |
| NFR-04 | C4 C5 C6 C7 C9 | 3.1–3.4، 4.1 | B/engine/optimization/nsga2.py، B/services/generation.py | POST P/generate، GET P/alternatives | QT-04 في T/test_reproducibility.py. تطابق الهندسة المؤهلة والقواعد والمؤشرات والترتيب عبر تشغيلين متطابقين دون الحقول الزمنية. |
| NFR-05 | C2 C6 C7 C9 | 2.3، 3.3، 3.4، 4.4 | B/engine/constraints/rules.py، B/engine/evaluation/metrics.py | POST /admin/constraints، GET A/evaluation | QT-05 في T/test_extension.py. يضاف قيد معاملي ومقياس في موضعي التوسعة مع بقاء واجهات التنسيق والبيانات الأساسية مستقرة. |
| NFR-06 | C4 C6 C7 | 2.3، 4.1، 4.4 | B/engine/generation/layout.py، B/engine/evaluation/metrics.py | POST P/generate، GET A/evaluation | QT-06 في T/test_extension.py. تعديل قاعدة وصيغة بإصدار جديد مع قياس نطاق التغيير وثبات قراءة النتائج السابقة. |
| NFR-07 | C2 C6 C9 | 1.2، 3.3، 4.3 | B/engine/constraints/rules.py، B/repositories/constraints.py | GET A/constraints | QT-07 في T/test_constraints.py. يطابق كل إصدار معتمد حالات نجاح وفشل وحدّ وانطباق وتعذر مستقلة. |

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
