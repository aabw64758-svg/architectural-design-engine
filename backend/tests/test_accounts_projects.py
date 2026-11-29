from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.credentials import digest_token
from app.main import create_app
from app.models import AuthSession, User


AUTH = "/api/v1/auth"
ADMIN = "/api/v1/admin/users"
PROJECTS = "/api/v1/projects"
PASSWORD = "local-fixture-passphrase"


def register(api, username):
    return api.post(f"{AUTH}/register", json={"username": username, "password": PASSWORD})


def login(api, username, password=PASSWORD):
    result = api.post(f"{AUTH}/login", json={"username": username, "password": password})
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "no-store"
    return result.json()["access_token"]


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_normalizes_unique_username_and_rejects_role_injection(api):
    accepted = register(api, "  مهندس.حجة ")
    assert accepted.status_code == 201
    assert accepted.json()["username"] == "مهندس.حجة"
    assert accepted.json()["role"] == "USER"
    assert "password" not in accepted.text
    assert register(api, "مهندس.حجة").status_code == 409

    rejected = api.post(
        f"{AUTH}/register",
        json={"username": "self-promoter", "password": "secret-short", "role": "ADMIN"},
    )
    assert rejected.status_code == 422
    assert "secret-short" not in rejected.text
    assert "ADMIN" not in rejected.text


def test_parallel_registrations_keep_one_canonical_account(api):
    with ThreadPoolExecutor(max_workers=2) as requests:
        results = list(requests.map(lambda username: register(api, username), ["RACE.User", "race.user"]))

    assert sorted(result.status_code for result in results) == [201, 409]
    with Session(api.app.state.db_engine) as db:
        users = list(db.scalars(select(User).where(User.username == "race.user")))
        assert len(users) == 1


def test_login_stores_argon2id_and_session_digest_and_logout_revokes(api):
    assert register(api, "Session.User").status_code == 201
    token = login(api, "SESSION.USER")
    headers = bearer(token)
    assert api.get(f"{AUTH}/me", headers=headers).json()["username"] == "session.user"
    with Session(api.app.state.db_engine) as db:
        user = db.scalar(select(User).where(User.username == "session.user"))
        assert user.password_hash.startswith("$argon2id$")
        assert PASSWORD not in user.password_hash
        session = db.get(AuthSession, digest_token(token))
        assert session.user_id == user.id
        assert session.token_hash != token

    assert api.post(f"{AUTH}/logout", headers=headers).status_code == 204
    assert api.get(f"{AUTH}/me", headers=headers).status_code == 401


def test_invalid_credentials_match_and_expired_tokens_are_rejected(api):
    assert register(api, "expiry.user").status_code == 201
    known = api.post(f"{AUTH}/login", json={"username": "expiry.user", "password": "wrong"})
    unknown = api.post(f"{AUTH}/login", json={"username": "missing.user", "password": "wrong"})
    assert known.status_code == unknown.status_code == 401
    assert known.json() == unknown.json()
    assert known.headers["www-authenticate"] == "Bearer"

    token = login(api, "expiry.user")
    with Session(api.app.state.db_engine) as db:
        session = db.get(AuthSession, digest_token(token))
        session.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    assert api.get(f"{AUTH}/me", headers=bearer(token)).status_code == 401


def test_two_owners_and_admin_cannot_read_or_modify_another_project(api, migrated_settings):
    assert register(api, "first.owner").status_code == 201
    assert register(api, "second.owner").status_code == 201
    owner = bearer(login(api, "first.owner"))
    stranger = bearer(login(api, "second.owner"))
    admin = bearer(login(api, "test.admin", "test-admin-password"))

    assert api.get(PROJECTS).status_code == 401
    assert api.post(PROJECTS, headers=owner, json={"name": "   "}).status_code == 422
    assert api.post(PROJECTS, headers=owner, json={"name": "desk\x00plan"}).status_code == 422
    assert api.post(
        PROJECTS, headers=owner, json={"name": "test", "user_id": "forged"},
    ).status_code == 422
    created = api.post(PROJECTS, headers=owner, json={"name": " مسودة بيت حجة "})
    assert created.status_code == 201
    project = created.json()
    assert project["name"] == "مسودة بيت حجة"
    path = f'{PROJECTS}/{project["id"]}'
    assert api.get(PROJECTS, headers=owner).json() == [project]
    for other in (stranger, admin):
        assert api.get(PROJECTS, headers=other).json() == []
        assert api.get(path, headers=other).status_code == 404
        assert api.patch(path, headers=other, json={"name": "modified"}).status_code == 404

    updated = api.patch(path, headers=owner, json={"name": "مسودة محدثة"})
    assert updated.status_code == 200
    assert updated.json()["updated_at"] > project["updated_at"]

    with TestClient(create_app(migrated_settings)) as reopened:
        owner = bearer(login(reopened, "first.owner"))
        assert reopened.get(path, headers=owner).json()["name"] == "مسودة محدثة"


def test_admin_can_manage_user_and_disabling_revokes_sessions(api):
    assert register(api, "manage.normal").status_code == 201
    normal = bearer(login(api, "manage.normal"))
    assert api.get(ADMIN, headers=normal).status_code == 403
    admin = bearer(login(api, "test.admin", "test-admin-password"))

    listed = api.get(ADMIN, headers=admin, params={"limit": 100})
    assert listed.status_code == 200
    admin_id = next(account["id"] for account in listed.json() if account["role"] == "ADMIN")
    assert api.patch(f"{ADMIN}/{admin_id}", headers=admin, json={"is_active": False}).status_code == 403

    created = api.post(ADMIN, headers=admin, json={"username": "managed.user", "password": PASSWORD})
    assert created.status_code == 201
    user_id = created.json()["id"]
    path = f"{ADMIN}/{user_id}"
    old_token = bearer(login(api, "managed.user"))
    updated = api.patch(path, headers=admin, json={"username": "renamed.user", "is_active": False})
    assert updated.status_code == 200
    assert updated.json()["is_active"] is False
    assert api.get(f"{AUTH}/me", headers=old_token).status_code == 401
    disabled = api.post(f"{AUTH}/login", json={"username": "renamed.user", "password": PASSWORD})
    assert disabled.status_code == 401

    assert api.patch(path, headers=admin, json={"is_active": True}).status_code == 200
    assert api.get(f"{AUTH}/me", headers=old_token).status_code == 401
    assert api.get(f"{AUTH}/me", headers=bearer(login(api, "renamed.user"))).status_code == 200


def test_auth_rate_limit_returns_retry_after(migrated_settings, monkeypatch):
    from app.auth import rate_limit

    monkeypatch.setattr(rate_limit, "monotonic", lambda: 121)
    settings = migrated_settings.model_copy(update={"auth_attempts_per_minute": 2})
    with TestClient(create_app(settings)) as client:
        for _ in range(2):
            rejected = client.post(f"{AUTH}/login", json={"username": "missing", "password": "wrong"})
            assert rejected.status_code == 401
        limited = register(client, "limited.user")
        assert limited.status_code == 429
        assert limited.headers["retry-after"] == "59"
