"""Models (the "M" in MVC). Data access only; business rules live in app/services."""

from app.models.role import (
    GRANTED_VIA_CONFIG_LIST,
    GRANTED_VIA_DEFAULT,
    GRANTED_VIA_GRANTED,
    PROJECT_LEAD,
    STUDENT,
    Role,
    RoleAssignment,
)
from app.models.user import User

__all__ = [
    "GRANTED_VIA_CONFIG_LIST",
    "GRANTED_VIA_DEFAULT",
    "GRANTED_VIA_GRANTED",
    "PROJECT_LEAD",
    "STUDENT",
    "Role",
    "RoleAssignment",
    "User",
]
