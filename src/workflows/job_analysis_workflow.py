import datetime
import functools
import hashlib
import inspect
import json
import logging
import re
from pathlib import Path
from typing import Callable

from src.agents.jd_parser import JDParser
from src.agents.profile_matcher import ProfileMatcher
from src.agents.material_generator import MaterialGenerator
from src.utils.llm_client import MockLLMClient, OpenAIClient
from src.tools.application_tracker import ApplicationTracker
from src.tools.file_loader import *
from src.tools.material_validator import MaterialValidator
from src.services.analysis_history import record_for_tracker, record_run
from src.tools.job_skill_breakdown import classify_job_skills

logger = logging.getLogger(__name__)

# def slugify_app_id(company: str, role: str) -> str:
#     raw = f"{company} {role}".lower().strip()
#     slug = re.sub(r"[^a-z0-9]+", "-", raw)
#     slug = slug.strip("-")
#     return slug or "unknown-application"

def looks_like_bad_field(value: str, max_words: int = 12) -> bool:
    if not value:
        return True

    value = value.strip()

    if value.lower() in {"not specified", "unknown", "n/a", "none"}:
        return True

    if len(value.split()) > max_words:
        return True

    if len(value) > 80:
        return True

    return False


UNKNOWN_FIELD = "not specified"


def tracker_safe_field(value: str) -> str:
    """Return the value if it looks like a real name or title, otherwise 'not specified'."""
    if looks_like_bad_field(value):
        return UNKNOWN_FIELD
    return value.strip()


def slugify_app_id(company: str, role: str, max_len: int = 80) -> str:
    company = (company or "").strip()
    role = (role or "").strip()

    if looks_like_bad_field(company):
        company = "unknown-company"

    if looks_like_bad_field(role):
        role = "unknown-role"

    raw = f"{company} {role}".lower()
    slug = re.sub(r"[^a-z0-9]+", "-", raw).strip("-")

    if not slug:
        slug = "unknown-application"

    digest = hashlib.md5(raw.encode("utf-8")).hexdigest()[:8]

    if len(slug) > max_len:
        slug = slug[:max_len].strip("-")

    return f"{slug}-{digest}"

# def clean_parsed_jd_fields(parsed_jd):
#     if looks_like_bad_field(parsed_jd.company):
#         parsed_jd.company = infer_company_from_text_or_default(...)

#     if looks_like_bad_field(parsed_jd.role):
#         parsed_jd.role = infer_role_from_text_or_default(...)

#     return parsed_jd

def clean_label_prefix(value: str) -> str:
    prefixes = ["company:", "role:", "position:", "job title:", "title:"]
    cleaned = value.strip()
    lower = cleaned.lower()

    for prefix in prefixes:
        if lower.startswith(prefix):
            return cleaned[len(prefix):].strip()

    return cleaned

DEFAULT_APPLICATION_OUTPUT_ROOT = "outputs/applications"


def _analyse(
    jd_path: str = "data/sample_jd.txt",
    profile_path: str | None = "data/candidate_profile.example.json", 
    parsed_jd_output_path: str | None = None,
    match_result_output_path: str | None = None,
    match_report_output_path: str | None = None,
    cover_letter_output_path: str | None = None,
    linkedin_message_output_path: str | None = None,
    resume_bullets_output_path: str | None = None,
    app_tracker_path: str = "data/applications.json",
    app_status: str = "interested",
    app_notes: str = '',
    use_mock_llm: bool = True,
    generate_cover_letter: bool = False,
    generate_linkedin_message: bool = False,
    generate_resume_bullets: bool = False,
    save_application: bool = False,
    use_llm_matcher: bool = False,
    use_llm_jd_parser: bool = False,
    verbose: bool = True,
    output_dir: str | None = None,
    application_sink: Callable[[dict], None] | None = None,
):
    # Each account passes its own output_dir, so two accounts never write to the same files.
    application_root = output_dir or DEFAULT_APPLICATION_OUTPUT_ROOT
    if verbose:
        print("AI Job Application Assistant Agent")
        print("=" * 45)

    # 1. Load input files
    job_description = load_text(jd_path)
    candidate_profile = load_json(profile_path)

    if verbose:
        print(f"Loaded job description: {jd_path}")
        print(f"Loaded candidate profile: {profile_path}")
        print()

    # 2. Parse JD
    llm_client = MockLLMClient()

    needs_llm = (
        use_llm_jd_parser
        or use_llm_matcher
        or generate_cover_letter
        or generate_linkedin_message
        or generate_resume_bullets
    )
    if needs_llm:
        if use_mock_llm:
            llm_client = MockLLMClient()
            if verbose:
                print('Using MockLLMClient as api placeholder.')
        else:
            llm_client = OpenAIClient()
            if verbose:
                print('Using real LLM API as backend.')

    if use_llm_jd_parser:
        parser = JDParser(llm_client=llm_client)
    else:
        parser = JDParser()

    parsed_jd = parser.parse(
        job_description,
        use_llm_parser=use_llm_jd_parser,
    )

    app_id = slugify_app_id(parsed_jd.company, parsed_jd.role)
    app_folder = f"{application_root}/{app_id}"

    if parsed_jd_output_path is None:
        parsed_jd_output_path = f"{app_folder}/parsed_jd.json"

    if match_result_output_path is None:
        match_result_output_path = f"{app_folder}/match_result.json"

    if match_report_output_path is None:
        match_report_output_path = f"{app_folder}/match_report.md"

    if cover_letter_output_path is None:
        cover_letter_output_path = f"{app_folder}/cover_letter.md"

    if linkedin_message_output_path is None:
        linkedin_message_output_path = f"{app_folder}/linkedin_message.md"

    if resume_bullets_output_path is None:
        resume_bullets_output_path = f"{app_folder}/resume_bullets.md"

    save_json(
        parsed_jd_output_path,
        parsed_jd.model_dump_json(indent=2)
    )

    if verbose:
        print("Parsed JD")
        print("-" * 45)
        print(f"Company: {parsed_jd.company}")
        print(f"Role: {parsed_jd.role}")
        print(f"Employment type: {parsed_jd.employment_type}")
        print(f"Location: {parsed_jd.location}")
        print(f"Start date: {parsed_jd.start_date}")
        print(f"Duration: {parsed_jd.duration}")
        print(f"Responsibilities: {len(parsed_jd.responsibilities)}")
        print(f"Required skills: {len(parsed_jd.required_skills)}")
        print(f"Preferred skills: {len(parsed_jd.preferred_skills)}")
        print(f"Tools: {parsed_jd.tools}")
        print(f"Domains: {parsed_jd.domains}")
        print(f"Saved parsed JD to {parsed_jd_output_path}")
        print()

    # 3. Match candidate profile

    if generate_cover_letter or generate_linkedin_message or generate_resume_bullets:
        validator = MaterialValidator()
        generator = MaterialGenerator(llm_client=llm_client)

    if use_llm_matcher:
        matcher = ProfileMatcher(llm_client=llm_client)
    else:
        matcher = ProfileMatcher()

    match_result = matcher.match(
        parsed_jd=parsed_jd,
        candidate_profile=candidate_profile,
        use_llm_matcher=use_llm_matcher,
    )

    save_json(
        match_result_output_path,
        match_result.model_dump_json(indent=2)
    )

    if verbose:
        print("Profile Match Result")
        print("-" * 45)
        print(f"Match score: {match_result.match_score}")
        print(f"Matched required skills: {len(match_result.matched_required_skills)}")
        print(f"Missing required skills: {len(match_result.missing_required_skills)}")
        print(f"Matched preferred skills: {len(match_result.matched_preferred_skills)}")
        print(f"Missing preferred skills: {len(match_result.missing_preferred_skills)}")
        print(f"Matched tools: {match_result.matched_tools}")
        print(f"Matched domains: {match_result.matched_domains}")
        print(f"Relevant projects: {match_result.relevant_projects}")
        print(f"Saved match result to {match_result_output_path}")
        print()

        print("Strengths")
        print("-" * 45)
        for strength in match_result.strengths:
            print(f"- {strength}")

        print()

        print("Gaps")
        print("-" * 45)
        for gap in match_result.gaps:
            print(f"- {gap}")

        print()

        print("Positioning Summary")
        print("-" * 45)
        print(match_result.positioning_summary)

    # 4. Generate Matching Report
    generator = MaterialGenerator(llm_client=llm_client)

    match_report = generator.generate_match_report(
        parsed_jd=parsed_jd,
        match_result=match_result,
        candidate_profile=candidate_profile
    )

    save_text(
        match_report_output_path,
        match_report
    )

    if verbose:
        print(f"Saved match report to {match_report_output_path}")

    if generate_cover_letter:
        cover_letter = generator.generate_cover_letter(
            parsed_jd=parsed_jd,
            match_result=match_result,
            candidate_profile=candidate_profile,
        )

        save_text(
            cover_letter_output_path,
            cover_letter
        )

        if verbose:
            print(f"Saved cover letter to {cover_letter_output_path}")
            print('Validating cover letter...')
        
        cover_letter_validation = validator.validate_cover_letter(cover_letter, parsed_jd, candidate_profile)
        if verbose:
            print(cover_letter_validation)

    if generate_linkedin_message:
        linkedin_message = generator.generate_linkedin_message(
            parsed_jd=parsed_jd,
            match_result=match_result,
            candidate_profile=candidate_profile,
        )

        save_text(
            linkedin_message_output_path,
            linkedin_message
        )

        if verbose:
            print(f"Saved LinkedIn message to {linkedin_message_output_path}")
            print('Validating LinkedIn message...')
        
        linkedin_message_validation = validator.validate_linkedin_message(linkedin_message, parsed_jd, candidate_profile)
        if verbose:
            print(linkedin_message_validation)
    
    if generate_resume_bullets:
        resume_bullets = generator.generate_resume_bullets(
            parsed_jd=parsed_jd,
            match_result=match_result,
            candidate_profile=candidate_profile,
        )

        save_text(
            resume_bullets_output_path,
            resume_bullets
        )

        if verbose:
            print(f"Saved recommended resume bullets to {resume_bullets_output_path}")
            print('Validating recommended resume bullets...')
        
        resume_bullets_validation = validator.validate_resume_bullets(resume_bullets, parsed_jd, candidate_profile)
        if verbose:
            print(resume_bullets_validation)

    # 5. Track the Application
    if save_application:
        # generate record for current job
        company = tracker_safe_field(parsed_jd.company)
        role = tracker_safe_field(parsed_jd.role)
        match_score = match_result.match_score
        create_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        record = {
            'id': app_id,
            'company': company,
            'role': role,
            'status': app_status,
            'match_score': match_score,
            'jd_path': jd_path,
            'match_report_path': match_report_output_path,
            'cover_letter_path': cover_letter_output_path,
            'linkedin_message_path': linkedin_message_output_path,
            'resume_bullets_path': resume_bullets_output_path,
            'notes': [app_notes] if app_notes else [],
            'created_at': create_time,
            'updated_at': create_time
        }

        if application_sink is not None:
            application_sink(record)
        else:
            tracker = ApplicationTracker(app_tracker_path)
            tracker.add_application(record_for_tracker(tracker.find_application(app_id), record))
        if verbose:
            print(f"Saved application record: {app_id}")

    if verbose:
        print()
        print("End-to-end test completed successfully.")

    skill_breakdown = classify_job_skills(
        parsed_jd.required_skills, parsed_jd.preferred_skills, candidate_profile or {},
    )
    res = {
        "parsed_jd": parsed_jd,
        "match_result": match_result,
        "skill_breakdown": skill_breakdown,
        "match_report_path": match_report_output_path,
        "cover_letter_path": cover_letter_output_path if generate_cover_letter else None,
        "linkedin_message_path": linkedin_message_output_path if generate_linkedin_message else None,
        "resume_bullets_path": resume_bullets_output_path if generate_resume_bullets else None,
        "application_id": app_id
    }

    return res


ANALYSIS_OPTION_KEYS = (
    "use_mock_llm",
    "use_llm_jd_parser",
    "use_llm_matcher",
    "generate_cover_letter",
    "generate_linkedin_message",
    "generate_resume_bullets",
)


def _read_input(read: Callable[[str], object], path: str | None) -> str | None:
    """Text of one input for the fingerprint. An unreadable input is marked, not raised: the run itself reports it."""
    if path is None:
        return None
    try:
        return json.dumps(read(path), sort_keys=True, default=str)
    except Exception:
        return f"unreadable:{path}"


def _input_fingerprint(jd_path: str, profile_path: str | None, options: dict) -> str:
    """Same posting, profile and options give the same fingerprint, so a repeated run can be recognised."""
    payload = {
        "jd": _read_input(load_text, jd_path),
        "profile": _read_input(load_json, profile_path),
        "options": options,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


MAX_ERROR_LENGTH = 300
_ABSOLUTE_PATH = re.compile(r"[A-Za-z]:[\\/][^\s'\"]*|/(?:[^\s'\"/]+/)+[^\s'\"]*")


def error_summary(error: Exception) -> str:
    """The error as stored with a failed run: no absolute paths, and at most MAX_ERROR_LENGTH characters."""
    text = _ABSOLUTE_PATH.sub("<path>", f"{type(error).__name__}: {error}")
    if len(text) > MAX_ERROR_LENGTH:
        text = text[: MAX_ERROR_LENGTH - 3] + "..."
    return text


def _failed_run(fingerprint: str, options: dict, error: Exception) -> dict:
    return {
        "input_hash": fingerprint,
        "status": "failed",
        "match_score": None,
        "parsed_jd_json": "{}",
        "match_result_json": "{}",
        "match_report_md": "",
        "options_json": json.dumps(options, sort_keys=True),
        "error": error_summary(error),
    }


def _completed_run(fingerprint: str, options: dict, result: dict) -> dict:
    parsed_jd = result["parsed_jd"]
    match_result = result["match_result"]
    return {
        "input_hash": fingerprint,
        "status": "completed",
        "match_score": match_result.match_score,
        "parsed_jd_json": parsed_jd.model_dump_json(),
        "match_result_json": match_result.model_dump_json(),
        "match_report_md": Path(result["match_report_path"]).read_text(encoding="utf-8"),
        "options_json": json.dumps(options, sort_keys=True),
        "error": "",
        "skill_breakdown_json": json.dumps(result["skill_breakdown"], ensure_ascii=False),
    }


@functools.wraps(_analyse)
def run_job_analysis(
    *args,
    owner_email: str | None = None,
    database_url: str | None = None,
    **kwargs,
):
    """Run the analysis. With owner_email, the run is stored for that account (even when tracking is off).

    Without owner_email nothing is stored in the database, as before (CLI and agent tools).
    With owner_email, app_tracker_path is ignored: applications go to the owner's database rows.
    """
    if owner_email is None:
        return _analyse(*args, **kwargs)

    arguments = inspect.signature(_analyse).bind(*args, **kwargs)
    arguments.apply_defaults()
    values = arguments.arguments
    options = {key: values[key] for key in ANALYSIS_OPTION_KEYS}
    fingerprint = _input_fingerprint(values["jd_path"], values["profile_path"], options)

    captured: list[dict] = []
    try:
        result = _analyse(*args, application_sink=captured.append, **kwargs)
    except Exception as error:
        _record_failure(owner_email, fingerprint, options, error, database_url)
        raise

    application = captured[0] if captured else None
    try:
        record_run(
            owner_email,
            _completed_run(fingerprint, options, result),
            application=application,
            run_application_key=result["application_id"],
            database_url=database_url,
        )
    except Exception:
        logger.exception("Analysis finished but its run could not be recorded for %s", owner_email)
        raise
    return result


def _record_failure(
    owner_email: str,
    fingerprint: str,
    options: dict,
    error: Exception,
    database_url: str | None,
) -> None:
    """Store the failed run. A recording error is logged; the caller re-raises the analysis error."""
    try:
        record_run(owner_email, _failed_run(fingerprint, options, error), database_url=database_url)
    except Exception:
        logger.exception("The failed analysis run could not be recorded for %s", owner_email)
