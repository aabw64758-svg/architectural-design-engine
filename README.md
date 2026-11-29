# محرك التوليد والتصميم المعماري الذكي

AI-Based Generative Architectural Design Engine

مشروع تخرج لتوليد مخططات معمارية أولية من بيانات الأرض ومتطلبات المستخدم، وفحصها وتقييمها ومقارنتها وتصدير تقارير عنها. الاعتماد النهائي من مسؤولية المهندس المختص.

توفّر واجهة React العربية تسجيل الدخول وإدارة المشاريع وعرض المخططات والمقارنة، مع صفحة للتحقق من جاهزية FastAPI وPostgreSQL. تضيف Phase 2 واجهات API للحسابات والجلسات وإدارة المستخدمين وحفظ المتطلبات السكنية. يدعم الإدخال فيلا أو منزلًا مستقلًا على أرض مستطيلة أو مربعة من طابق إلى ثلاثة. يوفّر Phase 3 محركًا هندسيًا مستقلًا ينتج بدائل بصيغة JSON. يضيف Phase 4 فحص القيود والتقييم والترتيب وفق الأوزان المدخلة. يستخدم Phase 5 خوارزمية NSGA-II ويتيح حفظ دفعات التوليد واستعادتها عبر API.

## التشغيل المحلي

يتطلب Python 3.11+ وNode.js 22.12+ وnpm وDocker يعمل مع Docker Compose v2. نفّذ من جذر المستودع بعد تشغيل Docker.

```text
python scripts/init_env.py
docker compose up -d --wait postgres
python -m venv .venv
```

ينشئ الأمر الأول ملف `.env` محليًا بكلمة مرور مولّدة ويحافظ على أي ملف موجود. عند تعارض المنفذ 5432 عدّل `POSTGRES_PORT` في `.env` قبل تشغيل الحاوية.

### الخادم

لـWindows PowerShell، من جذر المستودع.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

لـLinux وmacOS، من جذر المستودع.

```bash
.venv/bin/python -m pip install -r backend/requirements.txt
cd backend
../.venv/bin/python -m alembic upgrade head
../.venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### الواجهة

افتح طرفية أخرى في جذر المستودع.

```text
cd frontend
npm ci
npm run dev
```

افتح [الواجهة المحلية](http://127.0.0.1:5173/)، وصفحة [Swagger](http://127.0.0.1:8000/docs) لعرض عقد API. عند تعذّر الوصول إلى القاعدة تُظهر الواجهة حالة الخدمة وزر إعادة التحقق.

### تجربة الحسابات والمشاريع في Swagger

1. أنشئ حسابًا عاديًا عبر `POST /api/v1/auth/register` باسم من ثلاثة أحرف على الأقل وكلمة مرور من 12 حرفًا على الأقل.
2. ادخل عبر `POST /api/v1/auth/login`. من زر **Authorize** في Swagger، ألصق قيمة `access_token` وحدها. يستخدم Swagger ترويسة Bearer تلقائيًا.
3. أنشئ مسودة بإرسال `{"name":"مشروع تجريبي"}` إلى `POST /api/v1/projects`. تعرض `GET /api/v1/projects` مشاريع صاحب الجلسة. لإدخال الأرض والغرف والميزانية، استخدم مثال [عقد المتطلبات السكنية](docs/API_SPECIFICATION.md#متطلبات-المشروع-السكني).
4. استخدم `POST /api/v1/auth/logout` لإنهاء الجلسة من الخادم، ثم امسحها من نافذة **Authorize**.

لإنشاء حساب أدمن، ينفذ مسؤول البيئة من `backend` الأمر `../.venv/bin/python -m app.auth.bootstrap_admin project.admin` على Linux/macOS أو `..\.venv\Scripts\python.exe -m app.auth.bootstrap_admin project.admin` في PowerShell. يطلب الأمر كلمة المرور مرتين دون عرضها. تعمل مسارات الإدارة بعد الدخول بهذا الحساب.

يضبط `AUTH_SESSION_MINUTES` العمر الافتراضي للجلسة (480 دقيقة)، ويضبط `AUTH_ATTEMPTS_PER_MINUTE` حد التسجيل والدخول الإجمالي لكل عنوان في عملية خادم واحدة (10 محاولات). الإعدادات الحالية للتطوير المحلي على loopback.

## استخدام الواجهة العربية

افتح واجهة Vite بعد تشغيل الخادم. أنشئ حسابًا، ثم اختر «مشروع جديد» واملأ بيانات الأرض والغرف والميزانية واحفظها. أدخل معامل التكلفة ومصدره في لوحة «توليد بدائل». تعرض صفحة النتائج العدد المطلوب والعدد المحفوظ. عند القصور، تظهر رسالة المحرك وأعداد المحاولات المرفوضة إن بدأ البحث. يمكن اختيار بديلين أو أكثر للمقارنة. يتيح نموذج التوليد ترجيح استغلال المساحة أو التكلفة في ترتيب العرض. تعرض كل بطاقة مرتّبة الدرجة ومساهمة المؤشرين. تتيح المقارنة البصرية تبديل المرجع وعرض الطابق نفسه في المخططين بمقياس موحّد. تعرض الفروق مساحة الطابق المبنية وتكلفة المبنى ومبلغ التجاوز ونسبته. يتيح عارض المخطط التنقل بين الطوابق والتكبير والانتقال بالسحب أو الأسهم. تفتح `/#/health` صفحة التحقق من الخدمات.

تظهر شاشة الحسابات لحساب ADMIN بعد الدخول. تتيح شاشة التقرير إنشاء PDF عربي وتنزيله من بيانات البديل المحفوظة. تتيح الإدارة إنشاء قواعد هندسية وتجريبية وتعديلها وتعطيلها مع الاحتفاظ بتاريخها.

لتجربة النظام، اختر «تحميل مثال سكني» في صفحة «مشروع جديد». يملأ الزر بيانات فيلا من ثلاثة طوابق على أرض 18 × 22 م، بواجهة شرقية و11 غرفة. يمكنك تعديل البيانات ثم حفظها وتوليد المخططات. تملأ واجهة التوليد في جلسة المتصفح نفسها معاملًا تجريبيًا قابلًا للتعديل قدره 95,000 ريال يمني للمتر المربع عند استخدام عملة المثال (YER). القيمة مخصصة لعرض طريقة الحساب، ويُدخل المستخدم السعر ومصدره عند تقدير تكلفة مشروع فعلي.

## تجربة محرك التوليد

بعد تثبيت حزم Python، شغّل الأمر من مجلد `backend`. يستخدم المثال فيلا من 3 طوابق ويطلب 5 بدائل باستخدام البذرة 187.

```bash
../.venv/bin/python -m app.engine tests/fixtures/residential_villa.json --seed 187 --count 5 > alternatives.json
```

على Windows PowerShell استخدم `..\.venv\Scripts\python.exe -X utf8 -m app.engine tests/fixtures/residential_villa.json --seed 187 --count 5`. يمكن تشغيل هذا المثال دون تشغيل الخادم أو قاعدة البيانات. يسجّل الناتج البذرة والإعدادات وعدد المحاولات والبدائل الفعلية وأي سبب للقصور. [تصميم محرك الهندسة](docs/ENGINE_DESIGN.md)

## تجربة القيود والتقييم

من مجلد `backend`، أضف ملف الإعدادات إلى أمر المحرك لتضمين نتائج الفحص والمؤشرات والترتيب.

```bash
../.venv/bin/python -m app.engine tests/fixtures/residential_villa.json --count 5 --seed 187 --assessment tests/fixtures/experimental_residential_assessment.json > assessment.json
```

يحتوي ملف المثال قيودًا تجريبية قابلة للتعديل ومعامل تكلفة وأوزانًا للتجربة. يَعرض الناتج القياسات والحدود وأسباب النتائج، ويُسجّل الفحص القانوني بحالة «غير مُقيَّم». [القيود القابلة للضبط](docs/CONSTRAINTS.md) · [معادلات التقييم](docs/EVALUATION_METRICS.md)

## تجربة NSGA-II

نفّذ من مجلد `backend` بعد تثبيت الاعتماديات.

```bash
../.venv/bin/python -m app.engine tests/fixtures/residential_villa.json --assessment tests/fixtures/experimental_residential_assessment.json --optimize --seed 187 --count 10 > optimized.json
```

الميزانية هدف مرن افتراضيًا. يعرض `evaluation.budget` مبلغ التجاوز ونسبته وعقوبته، ويتيح `--budget-mode hard` تفعيل السقف الإلزامي لهذه التجربة. معامل التكلفة في المثال اصطناعي. لإجراء توليد محفوظ عبر Swagger، استخدم `POST /api/v1/projects/{project_id}/generate` بعد حفظ المتطلبات وتسجيل الدخول. [عقد التوليد](docs/API_SPECIFICATION.md#مسارات-phase-5) · [تصميم التحسين](docs/OPTIMIZATION.md)

## التقارير والإدارة

من عارض البديل اختر «التقرير»، ثم «إنشاء تقرير PDF» و«تنزيل PDF». يحفظ الخادم التقرير ويعيد الملف المحفوظ عند تكرار الطلب للقالب نفسه. تعتمد التقارير على متطلبات إصدار المشروع الذي استُخدم في التوليد.

يتطلب WeasyPrint مكتبات النظام Pango وHarfBuzz وFontconfig وخطًا عربيًا مثل Noto Sans Arabic. إذا احتاج النظام إلى تثبيتها، استخدم تعليمات المنصة المناسبة. [دليل WeasyPrint](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html)

في «الإدارة»، يضيف ADMIN قيدًا ويحدد نطاقه وحدّه وشدته وتفعيله. يطبق آخر إصدار نشط على الدفعات الجديدة ويحافظ السجل على الإصدارات السابقة. تظل المسودات القانونية معطلة إلى حين مراجعة النص الرسمي. [عقد API](docs/API_SPECIFICATION.md#مسارات-phase-7)

## الاختبارات

ابدأ بتشغيل PostgreSQL كما سبق. شغّل اختبارات API من داخل `backend` باستخدام `../.venv/bin/python -m pytest -q` على Linux وmacOS أو `..\.venv\Scripts\python.exe -m pytest -q` على Windows PowerShell. تنشئ اختبارات الحسابات قاعدة مؤقتة خاصة بها داخل PostgreSQL وتطبق الترحيلات عليها، ثم تزيل تلك القاعدة. يحتاج مستخدم الاختبار صلاحية إنشاء قاعدة بيانات.

بعد تشغيل الخادم والواجهة، نفّذ من داخل `frontend`.

```text
npm run build
npx playwright install chromium
npm run test:e2e
```

يمكن اختيار Chromium مثبت محليًا بضبط `CHROMIUM_EXECUTABLE_PATH`. يشغّل `npm run build` فحص TypeScript ويبني الواجهة. تشغّل اختبارات المتصفح طلبات حقيقية إلى API وPostgreSQL. استخدم قاعدة تطوير أو اختبار معزولة لأنها تنشئ حسابات ومشاريع اختبار. لاختبار الإدارة اضبط `E2E_ADMIN_USERNAME` و`E2E_ADMIN_PASSWORD` بحساب اختبار على القاعدة المعزولة. يدعم `E2E_BASE_URL` عنوان واجهة اختبار بديلًا.

لإيقاف العمل المحلي اضغط Ctrl+C في الطرفيتين ونفّذ `docker compose stop postgres` من جذر المستودع. تحتفظ Docker بالبيانات في وحدة تخزين مسماة. إعادة تشغيل الحاوية تستخدم الإعدادات التي أنشئت بها قاعدة البيانات.

## التوثيق

- [تقرير التحقق ودليل عرض المشروع](docs/DELIVERY.md)
- [المتطلبات وتحليل التقرير](docs/REQUIREMENTS.md)
- [مصفوفة التتبع والقبول](docs/TRACEABILITY_MATRIX.md)
- [حالة المشروع وفحص البيئة](docs/PROJECT_STATUS.md)
- [القرارات والمخاطر](docs/DECISIONS.md)
- [البنية والهيكل المقترح](docs/ARCHITECTURE.md)
- [خطة التنفيذ وربط WBS](docs/IMPLEMENTATION_PLAN.md)
- [خطة الاختبار](docs/TEST_PLAN.md)
- [تصميم البيانات](docs/DATABASE_DESIGN.md)
- [عقد API الأولي](docs/API_SPECIFICATION.md)
- [الهندسة والتوليد](docs/ENGINE_DESIGN.md)
- [التحسين باستخدام NSGA-II](docs/OPTIMIZATION.md)
- [التحقق من القيود](docs/CONSTRAINTS.md)
- [مؤشرات التقييم](docs/EVALUATION_METRICS.md)
- [سجل التغييرات](docs/CHANGELOG.md)
