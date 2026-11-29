import { useState } from "react";
import type { Alternative, Rect } from "../services/api";
import { difference, formatMeasurement } from "../services/measurements";
import { floorNames, initialViewport, PlanCanvas, planFrame, PlanZoom } from "./PlanCanvas";

export type ComparisonRow = Alternative & { id: string; label: string };
type Measurement = { value: string | null; unit: string; precision: number };

function floorArea(boundary: Rect): string {
  return boundary.area_m2 ?? String(Number(boundary.width) * Number(boundary.depth));
}

function measurements(row: ComparisonRow, boundary: Rect): Measurement[] {
  const cost = row.evaluation.estimated_cost;
  const budget = row.evaluation.budget;
  return [
    { value: floorArea(boundary), unit: "م²", precision: 3 },
    { value: cost.value, unit: cost.unit, precision: 2 },
    { value: budget?.overrun_amount ?? null, unit: budget?.currency ?? "", precision: 2 },
    { value: budget?.overrun_percent ?? null, unit: "٪", precision: 2 },
  ];
}

const labels = [
  "مساحة الطابق المبنية", "التكلفة التقديرية للمبنى", "مبلغ تجاوز الميزانية", "نسبة تجاوز الميزانية",
];
const deltaLabels = [
  "فرق مساحة الطابق", "فرق تكلفة المبنى", "فرق مبلغ التجاوز", "فرق نسبة التجاوز",
];

function MeasurementValue({ measurement, signed = false }: { measurement: Measurement; signed?: boolean }) {
  if (measurement.value === null) return <>غير متاح</>;
  return <><bdi dir="ltr">{formatMeasurement(measurement.value, measurement.precision, signed)}</bdi>{measurement.unit && <> {measurement.unit}</>}</>;
}

export function ComparisonPlans({ rows }: { rows: [ComparisonRow, ComparisonRow, ...ComparisonRow[]] }) {
  const [referenceId, setReferenceId] = useState(rows[0].id);
  const [candidateId, setCandidateId] = useState(rows[1].id);
  const [level, setLevel] = useState<number>();
  const [viewport, setViewport] = useState(initialViewport);
  const reference = rows.find((row) => row.id === referenceId) ?? rows[0];
  const candidate = rows.find((row) => row.id === candidateId) ?? rows[1];
  const commonLevels = reference.plan.floors.filter((floor) => candidate.plan.floors.some((other) => other.level === floor.level));
  const referenceFloor = commonLevels.find((floor) => floor.level === level) ?? commonLevels[0];
  const candidateFloor = candidate.plan.floors.find((floor) => floor.level === referenceFloor?.level);
  const frame = planFrame(reference.plan.site, candidate.plan.site);

  function swap() {
    setReferenceId(candidate.id);
    setCandidateId(reference.id);
  }

  const options = (except: string) => rows.filter((row) => row.id !== except).map((row) =>
    <option key={row.id} value={row.id}>البديل {row.label}</option>,
  );

  return <section className="panel comparison-plans stack" aria-labelledby="comparison-plans-heading">
    <div className="row-title">
      <h2 id="comparison-plans-heading">المقارنة البصرية</h2>
      <button type="button" className="secondary" onClick={swap}>تبديل المرجع والمقارَن</button>
    </div>
    {rows.length > 2 && <div className="fields">
      <label>البديل المرجعي<select value={reference.id} onChange={(event) => setReferenceId(event.target.value)}>{options(candidate.id)}</select></label>
      <label>البديل المقارَن<select value={candidate.id} onChange={(event) => setCandidateId(event.target.value)}>{options(reference.id)}</select></label>
    </div>}
    {referenceFloor && candidateFloor ? <>
      <div className="plan-toolbar comparison-toolbar">
        <label>الطابق المشترك<select aria-label="الطابق المشترك" value={referenceFloor.level} onChange={(event) => setLevel(Number(event.target.value))}>
          {commonLevels.map((floor) => <option key={floor.level} value={floor.level}>{floorNames[floor.level]}</option>)}
        </select></label>
        <PlanZoom viewport={viewport} setViewport={setViewport} />
      </div>
      <p className="muted">المخططان بالمقياس نفسه. يُزامَن التكبير والتحريك بينهما.</p>
      <PlanPair reference={reference} candidate={candidate} frame={frame}
        referenceFloor={referenceFloor} candidateFloor={candidateFloor} viewport={viewport} setViewport={setViewport} />
    </> : <p className="notice" role="status">لا يوجد طابق مشترك محفوظ لهذا الزوج.</p>}
  </section>;
}

function PlanPair({ reference, candidate, frame, referenceFloor, candidateFloor, viewport, setViewport }: {
  reference: ComparisonRow; candidate: ComparisonRow; frame: ReturnType<typeof planFrame>;
  referenceFloor: ComparisonRow["plan"]["floors"][number]; candidateFloor: ComparisonRow["plan"]["floors"][number];
  viewport: typeof initialViewport; setViewport: Parameters<typeof PlanCanvas>[0]["setViewport"];
}) {
  const pairs = [
    { row: reference, floor: referenceFloor, role: "المرجع", values: measurements(reference, referenceFloor.boundary) },
    { row: candidate, floor: candidateFloor, role: "المقارَن", values: measurements(candidate, candidateFloor.boundary) },
  ];
  const [a, b] = pairs;

  return <>
    <div className="comparison-grid">
      {pairs.map(({ row, floor, role, values }) => <figure className="comparison-plot stack" key={role}>
        <figcaption className="row-title">
          <strong>{role} · البديل {row.label}</strong>
          <a href={`#/alternatives/${row.id}`}>تفاصيل البديل</a>
        </figcaption>
        <PlanCanvas plan={row.plan} floor={floor} frame={frame} viewport={viewport} setViewport={setViewport}
          label={`مخطط ${role} للطابق ${floorNames[floor.level]}`} />
        <dl className="comparison-values">
          {values.map((item, index) => <div key={labels[index]}>
            <dt>{labels[index]}</dt><dd><MeasurementValue measurement={item} /></dd>
          </div>)}
        </dl>
      </figure>)}
    </div>
    <h3 className="comparison-deltas-heading">الفروق عن البديل {reference.label}</h3>
    <p className="muted">القيمة الموجبة تعني زيادة في البديل المقارَن، والسالبة تعني انخفاضًا.</p>
    <dl className="comparison-values comparison-deltas" aria-label="الفروق عن المخطط المرجعي">
      {b.values.map((item, index) => {
        const baseline = a.values[index];
        const delta = item.value !== null && baseline.value !== null && item.unit === baseline.unit
          ? difference(item.value, baseline.value) : null;
        return <div key={deltaLabels[index]}>
          <dt>{deltaLabels[index]}</dt>
          <dd><MeasurementValue signed measurement={{ ...item, value: delta, unit: index === 3 ? "نقطة مئوية" : item.unit }} /></dd>
        </div>;
      })}
    </dl>
  </>;
}
