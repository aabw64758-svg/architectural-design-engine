import os
from pathlib import Path
from secrets import token_urlsafe


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    env_file = ROOT / ".env"
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    contents = example.replace("POSTGRES_PASSWORD=\n", f"POSTGRES_PASSWORD={token_urlsafe(32)}\n")
    try:
        fd = os.open(env_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        print(".env already exists.")
        return

    with os.fdopen(fd, "w", encoding="utf-8") as output:
        output.write(contents)
    print("Created .env for local development.")


if __name__ == "__main__":
    main()
