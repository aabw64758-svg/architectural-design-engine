import { useRef, type Dispatch, type PointerEvent, type SetStateAction } from "react";
import { number, type Plan, type Rect } from "../services/api";

export const floorNames = ["الأرضي", "الأول", "الثاني"];
export const roomLabels = { room: "غرفة", corridor: "ممر", stair: "درج", unassigned: "مساحة غير مخصصة" };

export type Viewport = { zoom: number; x: number; y: number };
export const initialViewport: Viewport = { zoom: 1, x: 0, y: 0 };
type SetViewport = Dispatch<SetStateAction<Viewport>>;

const bounds = (rect: Rect) => ({
  x: Number(rect.x), y: -Number(rect.y) - Number(rect.depth), width: Number(rect.width), height: Number(rect.depth),
});
const coordinates = (segment: { start: [string, string]; end: [string, string] }) => ({
  x1: Number(segment.start[0]), x2: Number(segment.end[0]),
  y1: -Number(segment.start[1]), y2: -Number(segment.end[1]),
});

export function planFrame(first: Rect, second = first) {
  const a = bounds(first);
  const b = bounds(second);
  const x = Math.min(a.x, b.x);
  const y = Math.min(a.y, b.y);
  return {
    x, y,
    width: Math.max(a.x + a.width, b.x + b.width) - x,
    height: Math.max(a.y + a.height, b.y + b.height) - y,
  };
}

export function PlanZoom({ viewport, setViewport }: { viewport: Viewport; setViewport: SetViewport }) {
  return <div className="actions">
    <button type="button" className="secondary" aria-label="تكبير المخطط" disabled={viewport.zoom >= 8} onClick={() => setViewport((value) => ({ ...value, zoom: Math.min(8, value.zoom * 1.35) }))}>+</button>
    <button type="button" className="secondary" aria-label="تصغير المخطط" disabled={viewport.zoom <= 0.75} onClick={() => setViewport((value) => ({ ...value, zoom: Math.max(0.75, value.zoom / 1.35) }))}>−</button>
    <button type="button" className="secondary" onClick={() => setViewport(initialViewport)}>إعادة ضبط العرض</button>
  </div>;
}

export function PlanCanvas({ plan, floor, frame, viewport, setViewport, label, selected }: {
  plan: Plan; floor: Plan["floors"][number]; frame: ReturnType<typeof planFrame>;
  viewport: Viewport; setViewport: SetViewport; label: string; selected?: string;
}) {
  const drag = useRef<{ x: number; y: number; startX: number; startY: number; pointer: number } | null>(null);
  const pad = Math.max(frame.width, frame.height) * 0.13;
  const viewWidth = (frame.width + 2 * pad) / viewport.zoom;
  const viewHeight = (frame.height + 2 * pad) / viewport.zoom;
  const originX = frame.x + (frame.width - viewWidth) / 2 + viewport.x;
  const originY = frame.y + (frame.height - viewHeight) / 2 + viewport.y;
  const scale = 10 ** Math.floor(Math.log10(frame.width / 4));
  const scaleX = frame.x;
  const scaleY = frame.y + frame.height + pad * 0.55;
  const fontSize = Math.max(frame.width, frame.height) / 42;
  function move(event: PointerEvent<SVGSVGElement>) {
    const current = drag.current;
    if (!current || event.pointerId !== current.pointer) return;
    const box = event.currentTarget.getBoundingClientRect();
    const unitsPerPixel = Math.max(viewWidth / box.width, viewHeight / box.height);
    setViewport((value) => ({
      ...value, x: current.startX - (event.clientX - current.x) * unitsPerPixel,
      y: current.startY - (event.clientY - current.y) * unitsPerPixel,
    }));
  }

  return <svg className="floor-svg" role="img" aria-label={label} tabIndex={0}
    viewBox={`${originX} ${originY} ${viewWidth} ${viewHeight}`}
    onKeyDown={(event) => {
      const direction = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
      if (!direction) return;
      event.preventDefault();
      setViewport((value) => ({ ...value, x: value.x + direction[0] * viewWidth / 12, y: value.y + direction[1] * viewHeight / 12 }));
    }}
    onPointerDown={(event) => {
      if (!event.isPrimary || event.button !== 0) return;
      event.currentTarget.setPointerCapture(event.pointerId);
      drag.current = { x: event.clientX, y: event.clientY, startX: viewport.x, startY: viewport.y, pointer: event.pointerId };
    }}
    onPointerMove={move} onLostPointerCapture={() => { drag.current = null; }}
  >
    <rect {...bounds(plan.site)} className="lot" />
    <rect {...bounds(plan.buildable)} className="buildable" />
    <rect {...bounds(floor.boundary)} className="footprint" />
    {floor.spaces.map((space) => {
      const box = bounds(space.bounds);
      const room = space.room_type ?? roomLabels[space.kind];
      return <g key={space.id}>
        <rect {...box} className={`space ${space.kind}${selected === space.id ? " selected" : ""}`}><title>{room} — {number(box.width * box.height, 6)} م²</title></rect>
        {space.kind !== "unassigned" && box.width > 4 * fontSize && box.height > 2 * fontSize && <text
          x={box.x + box.width / 2} y={box.y + box.height / 2} fontSize={Math.min(fontSize, box.width / (room.length + 1))}
          textAnchor="middle" dominantBaseline="middle">{room}</text>}
      </g>;
    })}
    {floor.walls.map((wall) => <line key={wall.id} {...coordinates(wall.segment)} className={wall.exterior ? "wall exterior" : "wall"} />)}
    {floor.doors.map((door) => <line key={door.wall_id} {...coordinates(door.segment)} className={door.external_entry ? "door entry" : "door"} />)}
    {floor.windows.map((window) => <line key={window.wall_id} {...coordinates(window.segment)} className="window" />)}
    <line className="scale" x1={scaleX} x2={scaleX + scale} y1={scaleY} y2={scaleY} />
    <text x={scaleX + scale} y={scaleY} dy="-0.3em" textAnchor="start" fontSize={fontSize}>{number(scale)} م</text>
  </svg>;
}
