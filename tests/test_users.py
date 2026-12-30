import pytest

from src.auth.users import MIN_PASSWORD_LENGTH, create_account, verify_login
from src.db.database import init_db, session_scope
from src.db.repositories import UserRepository

GOOD_PASSWORD = "correct-horse-battery"


@pytest.fixture
def database_url(tmp_path):
    url = f"sqlite:///{(tmp_path / 'jobmate.db').as_posix()}"
    init_db(url)
    return url


def test_created_account_can_sign_in(database_url):
    create_account("person@example.com", GOOD_PASSWORD, database_url)

    assert verify_login("person@example.com", GOOD_PASSWORD, database_url) is True


def test_email_is_case_insensitive(database_url):
    create_account("Person@Example.com", GOOD_PASSWORD, database_url)

    assert verify_login("  person@example.COM ", GOOD_PASSWORD, database_url) is True


def test_wrong_password_is_rejected(database_url):
    create_account("person@example.com", GOOD_PASSWORD, database_url)

    assert verify_login("person@example.com", "wrong-password-123", database_url) is False


def test_unknown_email_is_rejected(database_url):
    create_account("person@example.com", GOOD_PASSWORD, database_url)

    assert verify_login("nobody@example.com", GOOD_PASSWORD, database_url) is False


def test_password_is_not_stored_in_plain_text(database_url):
    create_account("person@example.com", GOOD_PASSWORD, database_url)

    with session_scope(database_url) as session:
        user = UserRepository(session).get_by_email("person@example.com")
        stored = f"{user.password_hash}{user.salt}"

    assert GOOD_PASSWORD not in stored
    assert user.password_hash and user.salt


def test_duplicate_email_is_rejected(database_url):
    create_account("person@example.com", GOOD_PASSWORD, database_url)

    with pytest.raises(ValueError, match="already exists"):
        create_account("PERSON@example.com", GOOD_PASSWORD, database_url)


def test_short_password_is_rejected(database_url):
    with pytest.raises(ValueError, match=str(MIN_PASSWORD_LENGTH)):
        create_account("person@example.com", "short", database_url)


def test_invalid_email_is_rejected(database_url):
    with pytest.raises(ValueError, match="valid email"):
        create_account("not-an-email", GOOD_PASSWORD, database_url)


def test_empty_database_means_no_accounts(database_url):
    assert verify_login("person@example.com", GOOD_PASSWORD, database_url) is False


def test_two_accounts_are_stored_separately(database_url):
    create_account("one@example.com", GOOD_PASSWORD, database_url)
    create_account("two@example.com", "another-password-1", database_url)

    with session_scope(database_url) as session:
        emails = [user.email for user in UserRepository(session).list_all()]

    assert emails == ["one@example.com", "two@example.com"]
    assert verify_login("one@example.com", "another-password-1", database_url) is False
    assert verify_login("two@example.com", "another-password-1", database_url) is True


def test_account_without_password_cannot_sign_in(database_url):
    with session_scope(database_url) as session:
        UserRepository(session).ensure("demo@example.com")

    assert verify_login("demo@example.com", GOOD_PASSWORD, database_url) is False
