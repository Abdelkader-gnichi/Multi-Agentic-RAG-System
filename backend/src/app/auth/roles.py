from enum import StrEnum


class Role(StrEnum):
    EMPLOYEE = "employee"
    MODERATOR = "moderator"
    ADMIN = "admin"


ROLE_HIERARCHY: dict[Role, int] = {
    Role.EMPLOYEE: 0,
    Role.MODERATOR: 1,
    Role.ADMIN: 2,
}


def has_permission(user_role: str, required_role: str) -> bool:
    """Return True if user_role meets or exceeds required_role in the hierarchy."""
    try:
        return ROLE_HIERARCHY[Role(user_role)] >= ROLE_HIERARCHY[Role(required_role)]
    except (KeyError, ValueError):
        return False
