import { useState } from "react";
import { FloorPlan } from "../components/FloorPlan";
import { ComparisonPlans } from "../components/ComparisonPlans";
import { ErrorNotice, Heading, Load, projectLink, runLink, useResource } from "../components/common";
import { message, metricLabels, number, type Evaluation, type Metric, type MetricName, type Report, type RequestApi, type Run, type SavedAlternative } from "../services/api";

const metrics = Object.keys(metricLabels) as MetricName[];
const units: Record<string, string> = { m: "م", m2: "م²", ratio: "نسبة", violations: "مخالفة", floors: "طوابق", rooms: "غرف" };
const checkLabels: Record<string, string> = {
  Passed: "مستوفى", Failed: "مخالف", "Not Applicable": "غير منطبق", "Not Evaluated": "غير مُقيَّم",
};
function metricValue(metric: Metric) {
  if (metric.value === null) return "غير متاح";
  if (metric.unit === "ratio") return `${number(Number(metric.value) * 100)}٪`;
  return `${number(metric.value)} ${metric.unit === "edges" ? "حافة" : metric.unit}`;
}
function Budget({ evaluation, showPenalty = false }: { evaluation: Evaluation; showPenalty?: boolean }) {
  const budget = evaluation.budget;
  return <div className={`budget-summary${Number(budget?.overrun_amount) > 0 ? " overrun" : ""}`}>
    <span>تجاوز الميزانية</span>
    <strong>{budget ? `${number(budget.overrun_amount)} ${budget.currency} · ${number(budget.overrun_percent)}٪` : "غير متاح"}</strong>
    {showPenalty && budget && <small>عقوبة التجاوز {number(budget.penalty)}</small>}
  </div>;
}
function MetricList({ evaluation }: { evaluation: Evaluation }) {
  return <dl className="metrics">{metrics.map((name) => <div key={name} title={evaluation[name].note}>
    <dt>{metricLabels[name]}</dt><dd>{metricValue(evaluation[name])}</dd>
    {evaluation[name].score !== null && <meter min={0} max={1} value={Number(evaluation[name].score)} aria-label={metricLabels[name]} />}
  </div>)}</dl>;
}
export function Alternatives({ request, project, runId }: { request: RequestApi; project: string; runId: string }) {
  const query = useResource<Run>(request, `/projects/${project}/generations/${runId}`);
  return <Load {...query}>{(run) => <RunResults key={run.id} run={run} />}</Load>;
}
function orderedAlternatives(run: Run) {
  const ranks = new Map(run.result.ranking?.ranked.map((row) => [row.alternative_id, row.position]));
  return [...run.result.alternatives].sort((a, b) =>
    (ranks.get(a.alternative_id) ?? Number.MAX_SAFE_INTEGER) - (ranks.get(b.alternative_id) ?? Number.MAX_SAFE_INTEGER));
}

function RunResults({ run }: { run: Run }) {
  const [selected, setSelected] = useState<string[]>([]);
  const rows = orderedAlternatives(run);
  const { geometry_settings: { requested }, settings: { budget_mode }, issue,
    evaluations, placement_rejections, hard_rejections } = run.result;
  const ranks = new Map(run.result.ranking?.ranked.map((entry) => [entry.alternative_id, entry]));
  const shortfall = run.alternative_count < requested;
  const compare = `${runLink(run.project_id, run.id)}/compare/${selected.join(",")}`;
  return <>
    <Heading title="البدائل المولّدة"><a href={projectLink(run.project_id)}>متطلبات المشروع</a></Heading>
    <div className="results-bar panel">
      <div><strong>المطلوب {number(requested)} · المحفوظ {number(run.alternative_count)}</strong><p className="muted">إصدار المشروع {number(run.project_version)} · جبهة Pareto تضم {number(run.result.pareto_front_size)} مخططًا</p></div>
      {selected.length >= 2 ? <a className="button" href={compare}>مقارنة {number(selected.length)} بدائل</a> : rows.length >= 2 && <button disabled>اختر بديلين للمقارنة</button>}
    </div>
    {(issue || shortfall) && <section className="panel stack generation-feedback" aria-labelledby="generation-feedback-title">
      <h2 id="generation-feedback-title">نتيجة البحث عن البدائل</h2>
      <p>{issue?.message ?? "لم يسجّل المحرك سببًا تفصيليًا لنقص عدد البدائل في هذه الدفعة."}</p>
      {budget_mode === "hard" && <p>كان سقف الميزانية الإلزامي مفعّلًا لهذه الدفعة.</p>}
      {evaluations > 0 && <dl className="metrics">
        <div><dt>محاولات البحث</dt><dd>{number(evaluations)}</dd></div>
        <div><dt>رُفضت لتعذّر توزيع الفراغات</dt><dd>{number(placement_rejections)}</dd></div>
        <div><dt>رُفضت بسبب قيود إلزامية</dt><dd>{number(hard_rejections)}</dd></div>
      </dl>}
      {shortfall && <div><a className="button secondary" href={projectLink(run.project_id)}>مراجعة المتطلبات وإعدادات التوليد</a></div>}
    </section>}
    <section className="cards result-cards">
      {rows.map((alternative, index) => {
        const id = run.alternative_ids[alternative.alternative_id];
        const rank = ranks.get(alternative.alternative_id);
        return <article className="panel stack" key={id}>
          <div className="row-title"><h2>البديل {number(index + 1)}</h2><label className="check"><input type="checkbox" checked={selected.includes(id)} aria-label={`اختيار البديل ${index + 1} للمقارنة`} onChange={(e) => setSelected(e.target.checked ? [...selected, id] : selected.filter((value) => value !== id))} />مقارنة</label></div>
          {rank && <details>
            <summary>درجة ترتيب العرض {number(Number(rank.score) * 100)}٪</summary>
            <dl className="metrics">{metrics.flatMap((metric) => {
              const contribution = rank.contributions[metric];
              return contribution === undefined ? [] : [
                <div key={metric}><dt>{metricLabels[metric]}</dt><dd>{number(Number(contribution) * 100)} نقطة من الدرجة</dd></div>,
              ];
            })}</dl>
          </details>}
          <MetricList evaluation={alternative.evaluation} /><Budget evaluation={alternative.evaluation} />
          <a className="button secondary" href={`#/alternatives/${id}`}>عرض المخطط</a>
        </article>;
      })}
    </section>
  </>;
}

export function AlternativePage({ request, id }: { request: RequestApi; id: string }) {
  const query = useResource<SavedAlternative>(request, `/alternatives/${id}`);
  return <Load {...query}>{(alt) => <>
    <Heading title="مخطط البديل"><div className="actions"><a href={runLink(alt.project_id, alt.generation_id)}>البدائل المولّدة</a><a href={`#/reports/${alt.id}`}>التقرير</a></div></Heading>
    <div className="editor-grid">
      <FloorPlan key={id} plan={alt.plan} />
      <section className="panel stack"><h2>التقييم</h2><MetricList evaluation={alt.evaluation} /><Budget evaluation={alt.evaluation} showPenalty />
        <p className="notice">التحقق القانوني {alt.evaluation.assessment.legal_status === "not_evaluated" ? "غير مُقيَّم" : alt.evaluation.assessment.legal_status}</p>
        <details><summary>شرح المؤشرات</summary><dl className="metrics">{metrics.map((name) => <div key={name}><dt>{metricLabels[name]}</dt><dd>{alt.evaluation[name].note}</dd></div>)}</dl></details>
        <details><summary>نتائج فحص القيود</summary><ul className="list">{alt.evaluation.assessment.checks.map((check, index) => <li key={`${check.rule.id}:${index}`}>
          <strong>{check.rule.name} · {checkLabels[check.status] ?? check.status}</strong>
          <span>{check.reason}</span>
          {check.measured !== null && <small>المقاس {number(check.measured)} · الحد {check.required === null ? "—" : number(check.required)} {check.unit ? units[check.unit] ?? check.unit : ""}</small>}
        </li>)}</ul></details>
      </section>
    </div>
  </>}</Load>;
}

export function Comparison({ request, project, runId, ids }: { request: RequestApi; project: string; runId: string; ids: string[] }) {
  const query = useResource<Run>(request, `/projects/${project}/generations/${runId}`);
  return <>
    <Heading title="مقارنة البدائل"><a href={runLink(project, runId)}>العودة إلى البدائل</a></Heading>
    <Load {...query}>{(run) => {
      const selected = orderedAlternatives(run).flatMap((alternative, index) => {
        const id = run.alternative_ids[alternative.alternative_id];
        return ids.includes(id) ? [{ ...alternative, id, label: number(index + 1) }] : [];
      });
      const [first, second, ...others] = selected;
      if (!first || !second) return <p className="panel">اختر بديلين على الأقل من الدفعة نفسها.</p>;
      return <div className="stack">
        <ComparisonPlans key={run.id} rows={[first, second, ...others]} />
        <div className="panel table-scroll"><table>
          <caption>النتائج ومحاور التقييم</caption>
          <thead><tr><th>المؤشر</th>{selected.map((row) => <th key={row.id}><a href={`#/alternatives/${row.id}`}>البديل {row.label}</a></th>)}</tr></thead>
          <tbody>{metrics.map((metric) => <tr key={metric}>
            <th>{metricLabels[metric]}</th>
            {selected.map((row) => <td key={row.id} title={row.evaluation[metric].note}>{metricValue(row.evaluation[metric])}</td>)}
          </tr>)}
          <tr><th>تجاوز الميزانية</th>{selected.map((row) => <td key={row.id}><Budget evaluation={row.evaluation} /></td>)}</tr></tbody>
        </table></div>
      </div>;
    }}</Load>
  </>;
}

export function ReportPage({ request, id }: { request: RequestApi; id: string }) {
  const query = useResource<SavedAlternative>(request, `/alternatives/${id}`);
  return <Load {...query}>{(alt) => <>
    <Heading title="ملخص البديل"><a href={`#/alternatives/${alt.id}`}>العودة إلى المخطط</a></Heading>
    <section className="panel stack"><MetricList evaluation={alt.evaluation} /><Budget evaluation={alt.evaluation} />
      <ReportFiles request={request} id={id} />
      <p>هذا المخطط ناتج عن نظام توليد معماري ذكي، ويُعد تصورًا أوليًا لأغراض الدراسة والمقارنة، ولا يمثل اعتمادًا هندسيًا نهائيًا أو مخططًا صالحًا للتنفيذ قبل مراجعته واعتماده من المهندس المختص.</p>
    </section>
  </>}</Load>;
}


function ReportFiles({ request, id }: { request: RequestApi; id: string }) {
  const query = useResource<Report[]>(request, `/alternatives/${id}/reports`);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  async function create() {
    setBusy("create"); setError("");
    try {
      await request(`/alternatives/${id}/reports`, { method: "POST" });
      query.refresh();
    } catch (failure) { setError(message(failure)); }
    finally { setBusy(""); }
  }
  async function download(report: Report) {
    setBusy(report.id); setError("");
    try {
      const pdf = await request<Blob>(`/reports/${report.id}/download`, { response: "blob" });
      const url = URL.createObjectURL(pdf);
      const link = document.createElement("a");
      link.href = url;
      link.download = `architectural-report-${report.id}.pdf`;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 15_000);
    } catch (failure) { setError(message(failure)); }
    finally { setBusy(""); }
  }
  return <div className="stack">
    <h2>تقارير PDF</h2>
    <Load {...query}>{(reports) => <>
      {reports.length ? <ul className="list">{reports.map((report) => <li key={report.id}>
        <div className="row-title">
          <span>القالب {report.template_version} · {new Date(report.created_at).toLocaleString("ar")}</span>
          <button type="button" className="secondary" disabled={Boolean(busy)} onClick={() => void download(report)}>{busy === report.id ? "جارٍ التنزيل…" : "تنزيل PDF"}</button>
        </div>
      </li>)}</ul> : <p className="muted">لا توجد تقارير محفوظة لهذا البديل.</p>}
    </>}</Load>
    <ErrorNotice error={error} />
    <div><button type="button" disabled={Boolean(busy) || query.resource.state === "loading"} onClick={() => void create()}>{busy === "create" ? "جارٍ إنشاء التقرير…" : "إنشاء تقرير PDF"}</button></div>
  </div>;
}
