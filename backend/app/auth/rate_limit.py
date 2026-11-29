from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request


class AuthRateLimiter:
    """Limit account creation and login per client address in one API process."""

    def __init__(
        self, maximum: int, *, message: str = "تجاوزت حد محاولات المصادقة. أعد المحاولة لاحقًا.",
    ) -> None:
        self.maximum = maximum
        self.message = message
        self.lock = Lock()
        self.window = -1
        self.attempts: dict[str, int] = {}

    def check(self, address: str) -> None:
        with self.lock:
            seconds = int(monotonic())
            window, offset = divmod(seconds, 60)
            if self.window != window:
                self.attempts.clear()
                self.window = window
            count = self.attempts.get(address, 0)
            if count >= self.maximum or (count == 0 and len(self.attempts) >= 4096):
                raise HTTPException(
                    status_code=429,
                    detail=self.message,
                    headers={"Retry-After": str(60 - offset)},
                )
            self.attempts[address] = count + 1


def limit_auth(request: Request) -> None:
    address = request.client.host if request.client else "unknown"
    request.app.state.auth_rate_limiter.check(address)
