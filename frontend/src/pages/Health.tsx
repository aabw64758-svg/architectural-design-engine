import { useEffect, useState } from "react";

import { checkHealth, type ServiceHealth } from "../health";

type HealthState = ServiceHealth | "checking" | "api-unavailable";

const healthStates = {
  checking: {
    heading: "جارٍ التحقق من الخدمات",
    detail: "نتحقق من اتصال الواجهة بالخادم وقاعدة البيانات.",
    api: "جارٍ التحقق",
    database: "جارٍ التحقق",
  },
  ready: {
    heading: "بيئة التطوير جاهزة",
    detail: "استجابت واجهة API ونجح الاتصال بقاعدة البيانات.",
    api: "متصلة",
    database: "متصلة",
  },
  "database-unavailable": {
    heading: "تعذّر الاتصال بقاعدة البيانات",
    detail: "استجاب الخادم. تحقق من تشغيل PostgreSQL ثم أعد المحاولة.",
    api: "متصلة",
    database: "غير متصلة",
  },
  "api-unavailable": {
    heading: "تعذّر الوصول إلى الخادم",
    detail: "تحقق من تشغيل FastAPI ثم أعد المحاولة.",
    api: "غير متصلة",
    database: "لم يُفحص الاتصال",
  },
} satisfies Record<HealthState, Record<"heading" | "detail" | "api" | "database", string>>;

export function Health() {
  const [health, setHealth] = useState<HealthState>("checking");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => {
      setHealth("api-unavailable");
      controller.abort();
    }, 6000);

    void checkHealth(controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) setHealth(result);
      })
      .catch(() => {
        if (!controller.signal.aborted) setHealth("api-unavailable");
      })
      .finally(() => window.clearTimeout(timeout));

    return () => {
      controller.abort();
      window.clearTimeout(timeout);
    };
  }, [attempt]);

  const state = healthStates[health];

  return (
    <main className="workspace">
      <header className="masthead">
        <h1>محرك التوليد والتصميم المعماري الذكي</h1>
      </header>

      <section className="health-panel" aria-label="جاهزية بيئة التطوير" data-health={health}>
        <div className="summary" role="status">
          <span className="status-dot" aria-hidden="true" />
          <div>
            <h2>{state.heading}</h2>
            <p>{state.detail}</p>
          </div>
        </div>
        <dl className="service-list" aria-label="حالة الخدمات">
          <div>
            <dt>واجهة <bdi>FastAPI</bdi></dt>
            <dd>{state.api}</dd>
          </div>
          <div>
            <dt>قاعدة بيانات <bdi>PostgreSQL</bdi></dt>
            <dd>{state.database}</dd>
          </div>
        </dl>
        <button
          type="button"
          disabled={health === "checking"}
          onClick={() => {
            setHealth("checking");
            setAttempt((previous) => previous + 1);
          }}
        >
          إعادة التحقق
        </button>
      </section>
    </main>
  );
}
