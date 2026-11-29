import argparse
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth.credentials import password_hasher
from app.core.config import Settings
from app.database.connection import build_engine
from app.repositories.accounts import add_account
from app.schemas.accounts import AccountCreate


def create_admin(db: Session, data: AccountCreate) -> None:
    add_account(db, data.username, password_hasher.hash(data.password.get_secret_value()), "ADMIN")
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an administrative account.")
    parser.add_argument("username")
    args = parser.parse_args()
    password = getpass("New administrator password: ")
    if password != getpass("Confirm password: "):
        parser.exit(1, "Passwords do not match.\n")

    try:
        data = AccountCreate(username=args.username, password=password)
    except ValidationError:
        parser.exit(1, "Use a valid username and a password of 12–128 characters.\n")

    engine = build_engine(Settings())
    try:
        with Session(engine) as db:
            create_admin(db, data)
    except IntegrityError:
        parser.exit(1, "Could not create the account. Check whether the username is already used.\n")
    except SQLAlchemyError:
        parser.exit(1, "Could not access the account tables. Check PostgreSQL and run Alembic.\n")
    finally:
        engine.dispose()

    print("Administrator account created.")


if __name__ == "__main__":
    main()
