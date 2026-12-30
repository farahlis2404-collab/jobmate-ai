"""Settings shared by the AI clients. Read from the environment, which the app loads from .env."""

import os

REQUEST_TIMEOUT_ENV = "LLM_TIMEOUT_SECONDS"
DEFAULT_REQUEST_TIMEOUT_SECONDS = 60.0
MAX_REQUEST_TIMEOUT_SECONDS = 300.0


def request_timeout_seconds() -> float:
    """Seconds to wait for one AI request. Unset means the default.

    An invalid value stops the client from being built, so a typo is found at once instead of
    silently using another timeout.
    """
    raw = (os.getenv(REQUEST_TIMEOUT_ENV) or "").strip()
    if not raw:
        return DEFAULT_REQUEST_TIMEOUT_SECONDS
    try:
        value = float(raw)
    except ValueError as error:
        raise ValueError(f"{REQUEST_TIMEOUT_ENV} must be a number of seconds, got '{raw}'.") from error
    if not 0 < value <= MAX_REQUEST_TIMEOUT_SECONDS:
        raise ValueError(
            f"{REQUEST_TIMEOUT_ENV} must be more than 0 and at most {MAX_REQUEST_TIMEOUT_SECONDS:g} seconds."
        )
    return value
