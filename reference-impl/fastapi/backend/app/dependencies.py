"""FastAPI dependency stubs.

Consumer projects supply real implementations — these stubs exist so
the module reference compiles standalone. Each one raises
NotImplementedError to make accidental "ran the module without wiring
auth" failures loud rather than silent.
"""
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.user_stub import User


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    raise NotImplementedError(
        "Consumer projects must provide get_db. The module reference "
        "does not own database connection setup."
    )
    yield  # unreachable, satisfies generator type


async def get_current_user(*args, **kwargs) -> User:
    raise NotImplementedError(
        "Consumer projects must provide get_current_user. Typical impl: "
        "decode JWT from Authorization header, fetch User by id."
    )


def require_role(roles):
    """Dependency factory — `Depends(require_role(['admin']))`.

    Consumer projects must implement: check user.is_admin (or
    equivalent role check) and raise HTTPException(403) on miss.
    """
    async def _checker(*args, **kwargs) -> User:
        raise NotImplementedError(
            "Consumer projects must provide require_role. The module "
            "calls it as a dependency factory but does not own role "
            "model semantics."
        )
    return _checker
