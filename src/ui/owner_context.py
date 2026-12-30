"""Who the current page is working for. Every page reads and writes through this account."""

from src.db.stores import DbApplicationStore
from src.tools.profile_manager import ANONYMOUS_OWNER
from src.ui.auth_page import signed_in_email


def current_owner() -> str:
    return signed_in_email() or ANONYMOUS_OWNER


def owner_tracker_store() -> DbApplicationStore:
    return DbApplicationStore(current_owner())
