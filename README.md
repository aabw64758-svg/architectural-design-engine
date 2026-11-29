# محرك التوليد والتصميم المعماري الذكي

AI-Based Generative Architectural Design Engine

مشروع تخرج لتوليد مخططات معمارية أولية من بيانات الأرض ومتطلبات المستخدم، وفحصها وتقييمها ومقارنتها وتصدير تقارير عنها. الاعتماد النهائي من مسؤولية المهندس المختص.

يتوفر أساس تشغيلي للمشروع في Phase 1. تعرض الواجهة العربية جاهزية FastAPI واتصاله بقاعدة PostgreSQL. تُنفّذ الحسابات والمشاريع والتوليد في المراحل التالية.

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
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

لـLinux وmacOS، من جذر المستودع.

```bash
.venv/bin/python -m pip install -r backend/requirements.txt
cd backend
../.venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### الواجهة

افتح طرفية أخرى في جذر المستودع.

```text
cd frontend
npm ci
npm run dev
```

افتح [واجهة الجاهزية المحلية](http://127.0.0.1:5173/)، وصفحة [Swagger](http://127.0.0.1:8000/docs) لعرض عقد API. عند تعذّر الوصول إلى القاعدة تُظهر الواجهة حالة الخدمة وزر إعادة التحقق.

## الاختبارات

ابدأ بتشغيل PostgreSQL كما سبق. شغّل اختبارات API من داخل `backend` باستخدام `../.venv/bin/python -m pytest -q` على Linux وmacOS أو `..\.venv\Scripts\python.exe -m pytest -q` على Windows PowerShell.

بعد تشغيل الخادم والواجهة، نفّذ من داخل `frontend`.

```text
npm run build
npx playwright install chromium
npm run test:e2e
```

يمكن اختيار Chromium مثبت محليًا بضبط `CHROMIUM_EXECUTABLE_PATH`. يشغّل `npm run build` فحص TypeScript ويبني الواجهة. يشغّل اختبار المتصفح طلبات حقيقية إلى API وPostgreSQL.

لإيقاف العمل المحلي اضغط Ctrl+C في الطرفيتين ونفّذ `docker compose stop postgres` من جذر المستودع. تحتفظ Docker بالبيانات في وحدة تخزين مسماة. إعادة تشغيل الحاوية تستخدم الإعدادات التي أنشئت بها قاعدة البيانات.

## التوثيق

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
