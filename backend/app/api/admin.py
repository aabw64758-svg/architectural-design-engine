from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.errors import DATA_RESPONSES
from app.auth.dependencies import require_admin
from app.database.session import Database
from app.models import User
from app.repositories.accounts import list_accounts, revoke_user_sessions
from app.schemas.accounts import AccountCreate, AccountUpdate, AccountView
from app.services.accounts import account_view, commit_account, register_user


router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
    responses=DATA_RESPONSES,
)


@router.get("/users")
def users(
    db: Database,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[AccountView]:
    return [account_view(account) for account in list_accounts(db, offset, limit)]


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(data: AccountCreate, db: Database) -> AccountView:
    return register_user(db, data)


@router.patch("/users/{user_id}")
def update_user(user_id: UUID, data: AccountUpdate, db: Database) -> AccountView:
    account = db.get(User, user_id, with_for_update=True)
    if account is None:
        raise HTTPException(status_code=404, detail="الحساب غير موجود.")
    if account.role.name != "USER":
        raise HTTPException(status_code=403, detail="لا يمكن تعديل حساب إداري من هذا المسار.")

    if data.username is not None:
        account.username = data.username
    if data.is_active is not None:
        account.is_active = data.is_active
        if not data.is_active:
            revoke_user_sessions(db, account.id)

    commit_account(db)
    return account_view(account)
