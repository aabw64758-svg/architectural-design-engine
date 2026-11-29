import { useState } from "react";
import { number, type Plan } from "../services/api";
import { floorNames, initialViewport, PlanCanvas, planFrame, PlanZoom, roomLabels } from "./PlanCanvas";

export function FloorPlan({ plan }: { plan: Plan }) {
  const [level, setLevel] = useState(0);
  const [viewport, setViewport] = useState(initialViewport);
  const [selected, setSelected] = useState("");
  const floor = plan.floors[level];
  if (!floor) return <p className="panel">لا توجد هندسة محفوظة لهذا البديل.</p>;
  return <section className="panel plan-panel stack">
    <div className="plan-toolbar">
      <label>الطابق<select aria-label="الطابق" value={level} onChange={(e) => {
        setLevel(Number(e.target.value)); setSelected(""); setViewport(initialViewport);
      }}>
        {plan.floors.map((floor, i) => <option key={floor.level} value={i}>{floorNames[floor.level]}</option>)}
      </select></label>
      <PlanZoom viewport={viewport} setViewport={setViewport} />
    </div>
    <PlanCanvas plan={plan} floor={floor} frame={planFrame(plan.site)} viewport={viewport} setViewport={setViewport}
      label={`مخطط الطابق ${floorNames[floor.level]}`} selected={selected} />
    <p className="muted">اسحب المخطط أو حرّكه بمفاتيح الأسهم. الخط الأخضر نافذة، والخط النحاسي مدخل.</p>
    <div className="table-scroll"><table><caption>أبعاد الفراغات ومساحاتها</caption>
      <thead><tr><th>الفراغ</th><th>الأبعاد (م)</th><th>المساحة (م²)</th></tr></thead>
      <tbody>{floor.spaces.map((space) => <tr key={space.id}>
        <th><button type="button" className="quiet" aria-pressed={selected === space.id} onClick={() => setSelected(selected === space.id ? "" : space.id)}>{space.room_type ?? roomLabels[space.kind]}</button></th>
        <td>{number(space.bounds.width, 3)} × {number(space.bounds.depth, 3)}</td>
        <td>{number(space.bounds.area_m2 ?? Number(space.bounds.width) * Number(space.bounds.depth), 6)}</td>
      </tr>)}</tbody>
    </table></div>
  </section>;
}
