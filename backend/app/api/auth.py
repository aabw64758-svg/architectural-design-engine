from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import delete

from app.api.errors import DATA_RESPONSES
from app.auth.dependencies import SignedIn
from app.auth.rate_limit import limit_auth
from app.database.session import Database
from app.models import AuthSession
from app.schemas.accounts import AccountCreate, AccountView, LoginInput, SessionView
from app.services.accounts import account_view, login_user, register_user


router = APIRouter(prefix="/auth", tags=["auth"], responses=DATA_RESPONSES)


@router.post("/register", status_code=status.HTTP_201_CREATED, dependencies=[Depends(limit_auth)])
def register(data: AccountCreate, db: Database) -> AccountView:
    return register_user(db, data)


@router.post("/login", dependencies=[Depends(limit_auth)])
def login(data: LoginInput, request: Request, response: Response, db: Database) -> SessionView:
    response.headers["Cache-Control"] = "no-store"
    return login_user(db, data, request.app.state.settings.auth_session_minutes)


@router.get("/me")
def me(identity: SignedIn, response: Response) -> AccountView:
    response.headers["Cache-Control"] = "no-store"
    return account_view(identity.user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(identity: SignedIn, db: Database) -> Response:
    db.execute(delete(AuthSession).where(AuthSession.token_hash == identity.auth_session.token_hash))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
