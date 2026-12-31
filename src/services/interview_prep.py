"""Interview preparation for one analysed job (F3). Generated on request, stored per prompt version.

Order of work in generate_prep:
1. Check the account owns the analysis run. Read the cached result if there is one (no model call).
2. Call the model outside any database transaction.
3. Validate the answer. Only then write one row. A failure writes nothing.
"""

import hashlib
import json
import logging
from collections.abc import Callable
from pathlib import Path

from src.auth.users import normalise_email
from src.db.database import session_scope
from src.db.repositories import InterviewPrepRepository, UserRepository, prep_to_record
from src.services.profiles import load_latest_profile
from src.tools.interview_prep_input import build_prep_input
from src.tools.interview_prep_validator import InvalidPrepOutput, validate_output

logger = logging.getLogger(__name__)

PROMPT_VERSION = "f3-v1"
MOCK_MODEL = "mock"
PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "interview_prep_prompt.txt"
MOCK_PER_KIND = {"matched": 3, "partial": 2, "missing": 2}
MOCK_BEHAVIOURAL = 3

# A generator takes the rendered prompt and the prepared input, and returns the model's raw text.
Generator = Callable[[str, dict], str]


class PrepNotFound(ValueError):
    """The analysis does not exist for this account. Same answer as 'no such analysis', so nothing leaks."""


class PrepError(ValueError):
    """Generation could not produce a usable result. The message is safe to show; nothing was saved."""


def render_prompt(prep_input: dict) -> str:
    template = PROMPT_PATH.read_text(encoding="utf-8")
    return template.replace("{requirements_text}", prep_input["requirements_text"]).replace(
        "{profile_text}", prep_input["profile_text"]
    )


def prompt_hash(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def _question_for_skill(item: dict, profile_evidence: str | None, status: str) -> dict:
    skill = item["skill"]
    if status == "gap":
        return {
            "type": "technical",
            "question": f"The job asks for {skill}. What related experience do you have, and how would you learn it quickly?",
            "why_asked": item["jd_evidence"],
            "answer_outline": ["Be honest about the gap.", "Name the closest related work you have."],
            "evidence_status": "gap",
            "profile_evidence": None,
        }
    return {
        "type": "technical",
        "question": f"How have you used {skill} in your work?",
        "why_asked": item["jd_evidence"],
        "answer_outline": [f"Name the project or role where you used {skill}.", "Explain what you did and the result."],
        "evidence_status": "profile",
        "profile_evidence": profile_evidence,
    }


def mock_generate(prompt: str, prep_input: dict) -> str:
    """Deterministic stand-in for the model. Built only from the analysis and profile text it is given.

    The questions are placeholders in wording only; every skill, reason and profile line comes from the input.
    """
    breakdown = prep_input["breakdown"]
    questions = [
        _question_for_skill(item, item["profile_evidence"], "profile")
        for item in breakdown["matched"][: MOCK_PER_KIND["matched"]]
    ]
    questions += [
        _question_for_skill(item, item["profile_evidence"], "profile")
        for item in breakdown["partial"][: MOCK_PER_KIND["partial"]]
    ]
    questions += [
        _question_for_skill(item, None, "gap")
        for item in breakdown["missing"][: MOCK_PER_KIND["missing"]]
    ]
    profile_lines = [line for line in prep_input["profile_text"].splitlines() if not line.startswith("skills.")]
    questions += [
        {
            "type": "behavioural",
            "question": "Walk me through the project from your background that is most relevant to this role.",
            "why_asked": "The job asks for hands-on experience with the skills above.",
            "answer_outline": ["Describe the problem and your part in it.", "Say what you would do differently."],
            "evidence_status": "profile",
            "profile_evidence": line,
        }
        for line in profile_lines[:MOCK_BEHAVIOURAL]
    ]
    return json.dumps({"questions": questions})


def _owner_id(session, owner_email: str) -> int | None:
    owner = UserRepository(session).get_by_email(normalise_email(owner_email))
    return None if owner is None else owner.id


def _load_run(owner_email: str, run_id: int, database_url: str | None) -> tuple[int, dict, dict]:
    with session_scope(database_url) as session:
        owner_id = _owner_id(session, owner_email)
        if owner_id is None:
            raise PrepNotFound("No such analysis.")
        run = InterviewPrepRepository(session).run_for_owner(owner_id, run_id)
        if run is None:
            raise PrepNotFound("No such analysis.")
        if run.skill_breakdown_json is None:
            raise PrepError("This analysis ran before F2b, so it has no skill breakdown to prepare from.")
        return owner_id, json.loads(run.parsed_jd_json), json.loads(run.skill_breakdown_json)


def generate_prep(
    owner_email: str,
    run_id: int,
    generate: Generator,
    *,
    model: str = MOCK_MODEL,
    regenerate: bool = False,
    database_url: str | None = None,
) -> dict:
    """Return {"row": record, "cached": bool}. Calls the model only when no cached result exists, or on regenerate."""
    owner_id, parsed_jd, breakdown = _load_run(owner_email, run_id, database_url)
    profile = load_latest_profile(owner_email, database_url=database_url)
    if profile is None:
        raise PrepError("Save a profile before generating interview preparation.")

    prep_input = build_prep_input(parsed_jd, breakdown, profile)
    prompt = render_prompt(prep_input)
    digest = prompt_hash(prompt)
    if not regenerate:
        with session_scope(database_url) as session:
            cached = InterviewPrepRepository(session).latest(owner_id, run_id, PROMPT_VERSION, digest)
        if cached is not None:
            return {"row": cached, "cached": True}

    try:
        raw = generate(prompt, prep_input)
    except Exception as error:
        logger.warning("interview prep generation failed: run=%s error=%s", run_id, type(error).__name__)
        raise PrepError(f"The model could not generate questions ({type(error).__name__}). Nothing was saved.") from None
    try:
        questions = validate_output(raw, prep_input["profile_text"])
    except InvalidPrepOutput as error:
        raise PrepError(f"{error} Nothing was saved.") from None

    content = {"questions": questions, "sections": prep_input["sections"], "truncated": prep_input["truncated"]}
    fields = {
        "prompt_version": PROMPT_VERSION,
        "prompt_hash": digest,
        "model": model,
        "content_json": json.dumps(content, ensure_ascii=False),
    }
    with session_scope(database_url) as session:
        row = InterviewPrepRepository(session).insert(owner_id, run_id, fields)
        record = prep_to_record(row)
    logger.info("interview prep stored: run=%s model=%s regenerate=%s", run_id, model, regenerate)
    return {"row": record, "cached": False}


def list_preps(owner_email: str, run_id: int, database_url: str | None = None) -> list[dict]:
    with session_scope(database_url) as session:
        owner_id = _owner_id(session, owner_email)
        if owner_id is None:
            return []
        return InterviewPrepRepository(session).list_for_run(owner_id, run_id)
