import datetime as dt

from pydantic import BaseModel


class StatusCounts(BaseModel):
    PENDING: int = 0
    CONFIRMED: int = 0
    COMPLETED: int = 0
    CANCELLED: int = 0
    NO_SHOW: int = 0


class ProfessionalOccupancy(BaseModel):
    professional_id: int
    name: str
    booked_minutes: int
    available_minutes: int
    occupancy_percent: float


class TopService(BaseModel):
    service_id: int
    name: str
    appointments: int


class ReportSummary(BaseModel):
    date_from: dt.date
    date_to: dt.date
    total: int
    by_status: StatusCounts
    occupancy: list[ProfessionalOccupancy]
    top_services: list[TopService]
