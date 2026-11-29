from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import AuthSession, Role, User


def find_by_username(db: Session, username: str, *, for_update: bool = False) -> User | None:
    statement = select(User).where(User.username == username)
    if for_update:
        statement = statement.with_for_update()
    return db.scalar(statement)


def add_account(db: Session, username: str, password_hash: str, role_name: str) -> User:
    role = db.scalars(select(Role).where(Role.name == role_name)).one()
    account = User(username=username, password_hash=password_hash, role=role)
    db.add(account)
    return account


def list_accounts(db: Session, offset: int, limit: int) -> list[User]:
    statement = select(User).order_by(User.created_at, User.id).offset(offset).limit(limit)
    return list(db.scalars(statement))


def revoke_user_sessions(db: Session, user_id: UUID) -> None:
    db.execute(delete(AuthSession).where(AuthSession.user_id == user_id))
