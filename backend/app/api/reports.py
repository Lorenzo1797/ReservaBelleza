import datetime as dt

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database import get_db
from app.models import Role
from app.schemas.reports import ReportSummary
from app.services import report_service
from app.services.auth_service import AuthContext

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/summary", response_model=ReportSummary)
def summary(
    date_from: dt.date | None = Query(None, alias="from"),
    date_to: dt.date | None = Query(None, alias="to"),
    db: Session = Depends(get_db),
    _: AuthContext = Depends(require_roles(Role.ADMIN)),
) -> ReportSummary:
    return report_service.summary(db, date_from, date_to)
