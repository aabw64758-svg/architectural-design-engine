from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from app.engine.constraints.models import CheckStatus
from app.engine.evaluation.models import Evaluation
from app.reports.drawing import floor_svg
from app.repositories.reports import ReportSource


TEMPLATE_VERSION = "1.0"
DISCLAIMER = (
    "هذا المخطط ناتج عن نظام توليد معماري ذكي، ويُعد تصورًا أوليًا لأغراض الدراسة والمقارنة، "
    "ولا يمثل اعتمادًا هندسيًا نهائيًا أو مخططًا صالحًا للتنفيذ قبل مراجعته واعتماده من المهندس المختص"
)
METRICS = {
    "space_utilization": "استغلال المساحة",
    "estimated_cost": "التكلفة التقديرية",
    "natural_lighting": "الإضاءة الطبيعية",
    "ventilation": "التهوية",
    "privacy": "الخصوصية",
    "constraint_satisfaction": "استيفاء القيود",
}
STATUS = {
    CheckStatus.PASSED: "مستوفى", CheckStatus.FAILED: "مخالف",
    CheckStatus.NOT_APPLICABLE: "غير منطبق", CheckStatus.NOT_EVALUATED: "غير مُقيَّم",
}
UNITS = {"ratio": "نسبة", "edges": "حافة", "m": "م", "m2": "م²", "floors": "طابق", "rooms": "غرفة", "violations": "مخالفة"}
FLOORS = {0: "الأرضي", 1: "الأول", 2: "الثاني"}
FACADES = {"north": "شمال", "south": "جنوب", "east": "شرق", "west": "غرب"}
SPACES = {"room": "غرفة", "corridor": "ممر", "stair": "درج", "unassigned": "مساحة غير مخصصة"}
ENV = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape=select_autoescape(["html"]),
)


class ReportUnavailable(RuntimeError):
    pass


def display(value: Decimal | str | int | None, digits: int = 2) -> str:
    if value is None:
        return "غير متاح"
    raw = f"{Decimal(value):,.{digits}f}"
    return raw.rstrip("0").rstrip(".") if digits else raw


def summarize(evaluation: Evaluation) -> tuple[list[str], list[str]]:
    strengths = [
        check.rule.name for check in evaluation.assessment.checks if check.status == CheckStatus.PASSED
    ]
    limitations = [
        f"{check.rule.name}: {check.reason}" for check in evaluation.assessment.checks
        if check.status in (CheckStatus.FAILED, CheckStatus.NOT_EVALUATED)
    ]
    budget = evaluation.budget
    if budget is not None:
        if budget.overrun_amount > 0:
            limitations.append(f"تجاوز الميزانية بمبلغ {display(budget.overrun_amount)} {budget.currency} بنسبة {display(budget.overrun_percent)}٪.")
        else:
            strengths.append("التكلفة التقديرية ضمن الميزانية.")
    missing = [label for metric, label in METRICS.items() if getattr(evaluation, metric).value is None]
    if missing:
        limitations.append("البيانات المطلوبة غير مكتملة لمؤشرات " + "، ".join(missing) + ".")
    limitations.append("التحقق القانوني اليمني غير مُقيَّم في هذه النسخة.")
    return strengths, limitations


def report_html(source: ReportSource, created_at: datetime) -> str:
    alternative, requirements = source.alternative, source.requirements
    evaluation = alternative.evaluation
    analysis = source.run_summary.get("assessment", {})
    rate = analysis.get("evaluation", {}).get("cost_rate")
    strengths, limitations = summarize(evaluation)
    metrics = []
    for key, label in METRICS.items():
        metric = getattr(evaluation, key)
        if metric.value is not None and metric.unit == "ratio":
            value = f"{display(metric.value * 100)}٪"
        else:
            value = display(metric.value) if metric.value is None else f"{display(metric.value)} {UNITS.get(metric.unit, metric.unit)}"
        metrics.append((label, value, metric.note))

    return ENV.get_template("residential.html").render(
        source=source, alternative=alternative, requirements=requirements,
        created_at=created_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        metrics=metrics, rate=rate, strengths=strengths, limitations=limitations, disclaimer=DISCLAIMER,
        status=STATUS, units=UNITS, floors=FLOORS, facades=FACADES, spaces=SPACES, display=display,
        drawings=tuple(Markup(floor_svg(alternative.plan, floor)) for floor in alternative.plan.floors),
        seed=source.run_summary.get("geometry_settings", {}).get("seed"),
    )


def render_pdf(source: ReportSource, created_at: datetime) -> bytes:
    try:
        from weasyprint import HTML
        from weasyprint.urls import URLFetchingError
    except (ImportError, OSError) as error:
        raise ReportUnavailable("WeasyPrint and its system libraries are required") from error

    def deny_fetch(_url: str):
        raise URLFetchingError("Report resources are embedded")

    try:
        return HTML(string=report_html(source, created_at), url_fetcher=deny_fetch).write_pdf()
    except OSError as error:
        raise ReportUnavailable("PDF generation failed") from error
