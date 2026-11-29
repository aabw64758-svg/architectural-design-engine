import re
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select

from app.auth.credentials import digest_token
from app.database.session import Database
from app.models import AuthSession, User


bearer = HTTPBearer(auto_error=False)


def invalid_credentials() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="بيانات الاعتماد غير صالحة.",
        headers={"WWW-Authenticate": "Bearer"},
    )


@dataclass(frozen=True)
class Identity:
    user: User
    auth_session: AuthSession


def require_identity(
    db: Database,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Identity:
    if credentials is None or not re.fullmatch(r"[A-Za-z0-9_-]{43}", credentials.credentials):
        raise invalid_credentials()

    auth_session = db.scalar(
        select(AuthSession)
        .join(AuthSession.user)
        .where(
            AuthSession.token_hash == digest_token(credentials.credentials),
            AuthSession.expires_at > func.now(),
            User.is_active.is_(True),
        )
    )
    if auth_session is None:
        raise invalid_credentials()

    return Identity(user=auth_session.user, auth_session=auth_session)


SignedIn = Annotated[Identity, Depends(require_identity)]


def require_admin(identity: SignedIn) -> Identity:
    if identity.user.role.name != "ADMIN":
        raise HTTPException(status_code=403, detail="هذه العملية متاحة لمدير النظام.")
    return identity


Admin = Annotated[Identity, Depends(require_admin)]
