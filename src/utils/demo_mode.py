"""Demo mode for a public portfolio deployment.

When JOBMATE_DEMO is on, the app never calls a paid LLM or embedding API, uploads are
turned off, and visitors enter through a single demo account instead of signing up.
"""

import os

DEMO_ENV_VAR = "JOBMATE_DEMO"
DEMO_EMAIL = "demo@jobmate.local"
_ON_VALUES = {"1", "true", "yes", "on"}


def is_demo_mode() -> bool:
    """Reads the process environment. The app entry point loads .env before this is called."""
    return os.getenv(DEMO_ENV_VAR, "").strip().lower() in _ON_VALUES


def can_upload_resume(email: str) -> bool:
    """Only real accounts may upload a resume. The shared demo account may not."""
    return email.strip().lower() != DEMO_EMAIL
