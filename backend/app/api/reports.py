from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy.exc import IntegrityError

from app.api.errors import DATA_RESPONSES
from app.auth.dependencies import SignedIn
from app.database.session import Database
from app.reports.render import TEMPLATE_VERSION, ReportUnavailable, render_pdf
from app.repositories import reports
from app.schemas.reports import ReportView


router = APIRouter(tags=["reports"], responses=DATA_RESPONSES)


def owned_source(alternative_id: UUID, db: Database, owner_id: UUID) -> reports.ReportSource:
    source = reports.find_source(db, alternative_id, owner_id)
    if source is None:
        raise HTTPException(status_code=404, detail="البديل غير موجود.")
    return source


@router.get("/alternatives/{alternative_id}/reports")
def list_reports(alternative_id: UUID, db: Database, identity: SignedIn) -> list[ReportView]:
    owned_source(alternative_id, db, identity.user.id)
    return [ReportView.model_validate(report) for report in reports.list_reports(db, alternative_id)]


@router.post(
    "/alternatives/{alternative_id}/reports", status_code=201,
    responses={200: {"model": ReportView, "description": "Current report already exists"}},
)
def create_report(alternative_id: UUID, db: Database, identity: SignedIn, response: Response) -> ReportView:
    owner = identity.user.id
    source = owned_source(alternative_id, db, owner)
    saved = reports.find_template(db, alternative_id, TEMPLATE_VERSION)
    if saved is not None:
        response.status_code = 200
        return ReportView.model_validate(saved)

    db.rollback()
    created_at = datetime.now(timezone.utc)
    try:
        pdf = render_pdf(source, created_at)
    except ReportUnavailable:
        raise HTTPException(status_code=503, detail="خدمة إنشاء PDF غير متاحة. تحقق من مكتبات العرض المحلية.") from None

    owned_source(alternative_id, db, owner)
    report = reports.add_report(db, alternative_id, TEMPLATE_VERSION, pdf, created_at)
    try:
        db.flush()
        output = ReportView.model_validate(report)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if getattr(getattr(error.orig, "diag", None), "constraint_name", None) != "uq_report_template":
            raise
        saved = reports.find_template(db, alternative_id, TEMPLATE_VERSION)
        if saved is None:
            raise
        response.status_code = 200
        return ReportView.model_validate(saved)
    return output


@router.get(
    "/reports/{report_id}/download",
    responses={200: {"content": {"application/pdf": {}}, "description": "Archived PDF"}},
    response_class=Response,
)
def download_report(report_id: UUID, db: Database, identity: SignedIn) -> Response:
    report = reports.find_owned_pdf(db, report_id, identity.user.id)
    if report is None:
        raise HTTPException(status_code=404, detail="التقرير غير موجود.")
    return Response(
        content=report.pdf, media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="architectural-report-{report.id}.pdf"',
            "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        },
    )
