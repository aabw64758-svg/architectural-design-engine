from decimal import Decimal
from xml.etree.ElementTree import Element, SubElement, tostring

from app.engine.geometry.models import BuildingPlan, FloorPlan, Rect, Segment


def rectangle(parent: Element, rect: Rect, *, fill: str, stroke: str = "none", line: Decimal = Decimal(0)) -> None:
    SubElement(parent, "rect", {
        "x": str(rect.x), "y": str(-rect.top), "width": str(rect.width), "height": str(rect.depth),
        "fill": fill, "stroke": stroke, "stroke-width": str(line),
    })


def draw_line(parent: Element, segment: Segment, color: str, weight: Decimal) -> None:
    SubElement(parent, "line", {
        "x1": str(segment.start[0]), "y1": str(-segment.start[1]),
        "x2": str(segment.end[0]), "y2": str(-segment.end[1]),
        "stroke": color, "stroke-width": str(weight),
    })


def floor_svg(plan: BuildingPlan, floor: FloorPlan) -> str:
    side = max(plan.site.width, plan.site.depth)
    margin, line, font = side / 16, side / 250, side / 34
    view = (plan.site.x - margin, -plan.site.top - margin, plan.site.width + 2 * margin, plan.site.depth + 2 * margin)
    svg = Element("svg", {
        "xmlns": "http://www.w3.org/2000/svg", "viewBox": " ".join(map(str, view)),
        "width": "640", "height": "300", "preserveAspectRatio": "xMidYMid meet",
    })
    rectangle(svg, plan.site, fill="#edf4ee", stroke="#628377", line=line)
    rectangle(svg, plan.buildable, fill="none", stroke="#ae8063", line=line / 2)
    rectangle(svg, floor.boundary, fill="#f9f8f3")
    colors = {"room": "#f2e1d1", "corridor": "#deeee3", "stair": "#cfdfe7", "unassigned": "#fbfaf5"}
    for index, space in enumerate(floor.spaces, start=1):
        rect = space.bounds
        rectangle(svg, rect, fill=colors[space.kind])
        if rect.width >= font * 2 and rect.depth >= font * 2:
            label = SubElement(svg, "text", {
                "x": str(rect.x + rect.width / 2), "y": str(-rect.y - rect.depth / 2 + font / 3),
                "font-size": str(font), "font-family": "DejaVu Sans", "text-anchor": "middle", "fill": "#173938",
            })
            label.text = str(index)
    for wall in floor.walls:
        draw_line(svg, wall.segment, "#284a49", line if wall.exterior else line / 2)
    for door in floor.doors:
        draw_line(svg, door.segment, "#b45d37" if door.external_entry else "#fffdfa", line * Decimal("1.5"))
    for window in floor.windows:
        draw_line(svg, window.segment, "#278673", line * Decimal("1.5"))
    scale = Decimal(10) ** (plan.site.width / 4).adjusted()
    scale_y = -plan.site.y + margin * Decimal("0.45")
    draw_line(svg, Segment(start=(plan.site.x, -scale_y), end=(plan.site.x + scale, -scale_y)), "#284a49", line)
    label = SubElement(svg, "text", {
        "x": str(plan.site.x + scale + font / 2), "y": str(scale_y + font / 3), "font-size": str(font),
        "font-family": "DejaVu Sans",
    })
    label.text = f"{scale:f} m"
    return tostring(svg, encoding="unicode")
