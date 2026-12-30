import httpx
import openai

from src.ui.llm_errors import CREDITS_MESSAGE, credits_message

CREDITS_DETAIL = (
    "Error code: 429 - You have no credits remaining. Add credits to continue using the API."
)


def _rate_limit_error(message: str) -> openai.RateLimitError:
    request = httpx.Request("POST", "https://api.example.com/v1/chat/completions")
    response = httpx.Response(429, request=request)
    return openai.RateLimitError(message, response=response, body=None)


def test_credits_error_returns_short_message():
    assert credits_message(_rate_limit_error(CREDITS_DETAIL)) == CREDITS_MESSAGE


def test_quota_error_returns_short_message():
    error = _rate_limit_error("Error code: 429 - insufficient_quota")

    assert credits_message(error) == CREDITS_MESSAGE


def test_plain_rate_limit_is_not_treated_as_credits():
    error = _rate_limit_error("Error code: 429 - Too many requests per minute.")

    assert credits_message(error) is None


def test_other_errors_are_not_treated_as_credits():
    assert credits_message(ValueError("You have no credits remaining")) is None
