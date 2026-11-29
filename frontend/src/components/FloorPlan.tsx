import { useRef, useState, type PointerEvent } from "react";
import { number, type Plan, type Rect } from "../services/api";

const floorNames = ["الأرضي", "الأول", "الثاني"];
const roomLabels = { room: "غرفة", corridor: "ممر", stair: "درج", unassigned: "مساحة غير مخصصة" };
const bounds = (rect: Rect) => ({
  x: Number(rect.x), y: -Number(rect.y) - Number(rect.depth), width: Number(rect.width), height: Number(rect.depth),
});
const coordinates = (segment: { start: [string, string]; end: [string, string] }) => ({
  x1: Number(segment.start[0]), x2: Number(segment.end[0]),
  y1: -Number(segment.start[1]), y2: -Number(segment.end[1]),
});

export function FloorPlan({ plan }: { plan: Plan }) {
  const [level, setLevel] = useState(0);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [selected, setSelected] = useState("");
  const drag = useRef<{ x: number; y: number; start: typeof pan; pointer: number } | null>(null);
  const floor = plan.floors[level];
  if (!floor) return <p className="panel">لا توجد هندسة محفوظة لهذا البديل.</p>;
  const site = bounds(plan.site);
  const pad = Math.max(site.width, site.height) * 0.13;
  const viewWidth = (site.width + 2 * pad) / zoom;
  const viewHeight = (site.height + 2 * pad) / zoom;
  const originX = site.x + (site.width - viewWidth) / 2 + pan.x;
  const originY = site.y + (site.height - viewHeight) / 2 + pan.y;
  const scale = 10 ** Math.floor(Math.log10(site.width / 4));
  const scaleX = site.x;
  const scaleY = site.y + site.height + pad * 0.55;
  const fontSize = Math.max(site.width, site.height) / 42;
  function reset() { setZoom(1); setPan({ x: 0, y: 0 }); }
  function move(event: PointerEvent<SVGSVGElement>) {
    const current = drag.current;
    if (!current || event.pointerId !== current.pointer) return;
    const box = event.currentTarget.getBoundingClientRect();
    const unitsPerPixel = Math.max(viewWidth / box.width, viewHeight / box.height);
    setPan({ x: current.start.x - (event.clientX - current.x) * unitsPerPixel, y: current.start.y - (event.clientY - current.y) * unitsPerPixel });
  }
  return <section className="panel plan-panel stack">
    <div className="plan-toolbar">
      <label>الطابق<select aria-label="الطابق" value={level} onChange={(e) => { setLevel(Number(e.target.value)); setSelected(""); reset(); }}>
        {plan.floors.map((floor, i) => <option key={floor.level} value={i}>{floorNames[floor.level]}</option>)}
      </select></label>
      <div className="actions">
        <button type="button" className="secondary" aria-label="تكبير المخطط" disabled={zoom >= 8} onClick={() => setZoom(Math.min(8, zoom * 1.35))}>+</button>
        <button type="button" className="secondary" aria-label="تصغير المخطط" disabled={zoom <= 0.75} onClick={() => setZoom(Math.max(0.75, zoom / 1.35))}>−</button>
        <button type="button" className="secondary" onClick={reset}>إعادة ضبط العرض</button>
      </div>
    </div>
    <svg className="floor-svg" role="img" aria-label={`مخطط الطابق ${floorNames[floor.level]}`} tabIndex={0}
      viewBox={`${originX} ${originY} ${viewWidth} ${viewHeight}`}
      onKeyDown={(event) => {
        const direction = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
        if (!direction) return;
        event.preventDefault();
        setPan((value) => ({ x: value.x + direction[0] * viewWidth / 12, y: value.y + direction[1] * viewHeight / 12 }));
      }}
      onPointerDown={(event) => {
        if (!event.isPrimary || event.button !== 0) return;
        event.currentTarget.setPointerCapture(event.pointerId);
        drag.current = { x: event.clientX, y: event.clientY, start: pan, pointer: event.pointerId };
      }}
      onPointerMove={move} onLostPointerCapture={() => { drag.current = null; }}
    >
      <rect {...site} className="lot" />
      <rect {...bounds(plan.buildable)} className="buildable" />
      <rect {...bounds(floor.boundary)} className="footprint" />
      {floor.spaces.map((space) => {
        const box = bounds(space.bounds);
        const label = space.room_type ?? roomLabels[space.kind];
        return <g key={space.id}>
          <rect {...box} className={`space ${space.kind}${selected === space.id ? " selected" : ""}`}><title>{label} — {number(box.width * box.height, 6)} م²</title></rect>
          {space.kind !== "unassigned" && box.width > 4 * fontSize && box.height > 2 * fontSize && <text
            x={box.x + box.width / 2} y={box.y + box.height / 2} fontSize={Math.min(fontSize, box.width / (label.length + 1))}
            textAnchor="middle" dominantBaseline="middle">{label}</text>}
        </g>;
      })}
      {floor.walls.map((wall) => <line key={wall.id} {...coordinates(wall.segment)} className={wall.exterior ? "wall exterior" : "wall"} />)}
      {floor.doors.map((door) => <line key={door.wall_id} {...coordinates(door.segment)} className={door.external_entry ? "door entry" : "door"} />)}
      {floor.windows.map((window) => <line key={window.wall_id} {...coordinates(window.segment)} className="window" />)}
      <line className="scale" x1={scaleX} x2={scaleX + scale} y1={scaleY} y2={scaleY} />
      <text x={scaleX + scale} y={scaleY} dy="-0.3em" textAnchor="start" fontSize={fontSize}>{number(scale)} م</text>
    </svg>
    <p className="muted">اسحب المخطط أو حرّكه بمفاتيح الأسهم. الخط الأخضر نافذة، والخط النحاسي مدخل.</p>
    <div className="table-scroll"><table><caption>أبعاد الفراغات ومساحاتها</caption>
      <thead><tr><th>الفراغ</th><th>الأبعاد (م)</th><th>المساحة (م²)</th></tr></thead>
      <tbody>{floor.spaces.map((space) => <tr key={space.id}>
        <th><button type="button" className="quiet" aria-pressed={selected === space.id} onClick={() => setSelected(selected === space.id ? "" : space.id)}>{space.room_type ?? roomLabels[space.kind]}</button></th>
        <td>{number(space.bounds.width, 3)} × {number(space.bounds.depth, 3)}</td>
        <td>{number(Number(space.bounds.width) * Number(space.bounds.depth), 6)}</td>
      </tr>)}</tbody>
    </table></div>
  </section>;
}
