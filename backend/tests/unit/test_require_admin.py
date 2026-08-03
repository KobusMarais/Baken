import pytest
from fastapi import HTTPException

from app.auth import require_admin
from app.models import User


def _user(is_admin: bool) -> User:
    return User(email="x@example.com", hashed_password="x", display_name="X", is_admin=is_admin)


def test_require_admin_passes_for_admin():
    admin = _user(is_admin=True)
    assert require_admin(admin) is admin


def test_require_admin_rejects_non_admin():
    with pytest.raises(HTTPException) as exc_info:
        require_admin(_user(is_admin=False))
    assert exc_info.value.status_code == 403
