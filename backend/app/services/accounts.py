from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from fastapi import HTTPException
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.credentials import digest_token, dummy_password_hash, password_hasher, verify_password
from app.auth.dependencies import invalid_credentials
from app.models import AuthSession, User
from app.repositories.accounts import add_account, find_by_username
from app.schemas.accounts import AccountCreate, AccountView, LoginInput, SessionView


def account_view(user: User) -> AccountView:
    return AccountView(
        id=user.id,
        username=user.username,
        role=user.role.name,
        is_active=user.is_active,
        created_at=user.created_at,
    )


def commit_account(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if getattr(getattr(error.orig, "diag", None), "constraint_name", None) == "users_username_key":
            raise HTTPException(status_code=409, detail="اسم المستخدم مستخدم بالفعل.") from None
        raise


def register_user(db: Session, data: AccountCreate) -> AccountView:
    user = add_account(db, data.username, password_hasher.hash(data.password.get_secret_value()), "USER")
    commit_account(db)
    return account_view(user)


def login_user(db: Session, data: LoginInput, ttl_minutes: int) -> SessionView:
    user = find_by_username(db, data.username, for_update=True)
    password = data.password.get_secret_value()
    encoded = user.password_hash if user else dummy_password_hash()
    if not verify_password(encoded, password) or user is None or not user.is_active:
        raise invalid_credentials()

    if password_hasher.check_needs_rehash(encoded):
        user.password_hash = password_hasher.hash(password)

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=ttl_minutes)
    token = token_urlsafe(32)
    db.execute(
        delete(AuthSession).where(AuthSession.user_id == user.id, AuthSession.expires_at <= now)
    )
    db.add(AuthSession(token_hash=digest_token(token), user_id=user.id, expires_at=expires_at))
    db.commit()
    return SessionView(access_token=token, expires_at=expires_at)
