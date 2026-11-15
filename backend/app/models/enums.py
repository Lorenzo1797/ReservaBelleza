import enum


class Role(str, enum.Enum):
    ADMIN = "ADMIN"
    RECEPTIONIST = "RECEPTIONIST"
    PROFESSIONAL = "PROFESSIONAL"
    CLIENT = "CLIENT"


class OperationMode(str, enum.Enum):
    INDEPENDENT = "INDEPENDENT"
    MULTI_PROFESSIONAL = "MULTI_PROFESSIONAL"


class Modality(str, enum.Enum):
    IN_PLACE = "IN_PLACE"
    HOME = "HOME"


class AppointmentStatus(str, enum.Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"
    NO_SHOW = "NO_SHOW"


def sql_in(column: str, values: type[enum.Enum] | list[str]) -> str:
    items = [v.value if isinstance(v, enum.Enum) else v for v in values]
    return f"{column} IN ({', '.join(repr(i) for i in items)})"
