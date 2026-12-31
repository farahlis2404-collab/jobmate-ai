"""F3 service: one model call per prompt version, cached views make none, failures store nothing, accounts stay separate."""

import copy
import json
from pathlib import Path

import pytest

from src.services import analysis_history as history
from src.services.interview_prep import (
    PrepError,
    PrepNotFound,
    generate_prep,
    list_preps,
    mock_generate,
)
from src.services.profiles import save_profile
from src.tools.job_skill_breakdown import classify_job_skills

PROFILE = json.loads(Path("data/candidate_profile.example.json").read_text(encoding="utf-8"))
REQUIRED = ["Experience with Python and PyTorch.", "Strong communication and documentation skills."]
PREFERRED = ["Experience with OCR, document AI, or multimodal AI systems."]
ALICE = "alice@example.com"
BOB = "bob@example.com"


@pytest.fixture
def database_url(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'f3.db').as_posix()}"
    monkeypatch.setenv("JOBMATE_DB_URL", url)
    return url


class CountingGenerator:
    """Stands in for a model. Returns the mock output and counts calls; can be told to fail."""

    def __init__(self, output: str | None = None, error: Exception | None = None):
        self.calls = 0
        self.output = output
        self.error = error

    def __call__(self, prompt: str, prep_input: dict) -> str:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.output if self.output is not None else mock_generate(prompt, prep_input)


def _record_analysis(owner: str, database_url: str, breakdown: bool = True) -> int:
    parsed = {"company": "Acme", "role": "Analyst", "required_skills": REQUIRED, "preferred_skills": PREFERRED}
    run = {
        "input_hash": "h" * 64, "status": "completed", "match_score": 60.0,
        "parsed_jd_json": json.dumps(parsed), "match_result_json": "{}", "match_report_md": "r",
        "options_json": "{}", "error": "",
        "skill_breakdown_json": json.dumps(classify_job_skills(REQUIRED, PREFERRED, PROFILE)) if breakdown else None,
    }
    return history.record_run(owner, run, database_url=database_url)


def _seed(database_url: str, breakdown: bool = True) -> int:
    save_profile(ALICE, "Main Profile", copy.deepcopy(PROFILE), database_url=database_url)
    return _record_analysis(ALICE, database_url, breakdown=breakdown)


def test_first_generate_makes_exactly_one_call_and_stores_one_row(database_url):
    run_id = _seed(database_url)
    generator = CountingGenerator()

    result = generate_prep(ALICE, run_id, generator, database_url=database_url)

    assert generator.calls == 1
    assert result["cached"] is False
    assert len(list_preps(ALICE, run_id, database_url=database_url)) == 1


def test_viewing_again_makes_no_call_and_returns_the_same_row(database_url):
    run_id = _seed(database_url)
    first = generate_prep(ALICE, run_id, CountingGenerator(), database_url=database_url)
    generator = CountingGenerator()

    second = generate_prep(ALICE, run_id, generator, database_url=database_url)

    assert generator.calls == 0
    assert second["cached"] is True
    assert second["row"]["id"] == first["row"]["id"]


def test_regenerate_calls_the_model_and_keeps_the_old_result(database_url):
    run_id = _seed(database_url)
    first = generate_prep(ALICE, run_id, CountingGenerator(), database_url=database_url)
    generator = CountingGenerator()

    result = generate_prep(ALICE, run_id, generator, regenerate=True, database_url=database_url)

    assert generator.calls == 1
    assert result["row"]["id"] != first["row"]["id"]
    kept = list_preps(ALICE, run_id, database_url=database_url)
    assert {row["id"] for row in kept} == {first["row"]["id"], result["row"]["id"]}


def test_failed_model_call_stores_nothing(database_url):
    run_id = _seed(database_url)

    with pytest.raises(PrepError):
        generate_prep(ALICE, run_id, CountingGenerator(error=TimeoutError("slow")), database_url=database_url)

    assert list_preps(ALICE, run_id, database_url=database_url) == []


def test_invalid_model_output_stores_nothing(database_url):
    run_id = _seed(database_url)

    with pytest.raises(PrepError):
        generate_prep(ALICE, run_id, CountingGenerator(output="not json"), database_url=database_url)

    assert list_preps(ALICE, run_id, database_url=database_url) == []


def test_error_text_from_the_model_is_not_shown_to_the_user(database_url):
    run_id = _seed(database_url)

    with pytest.raises(PrepError) as info:
        generate_prep(ALICE, run_id, CountingGenerator(error=RuntimeError("key sk-SECRETVALUE failed")),
                      database_url=database_url)

    assert "sk-SECRETVALUE" not in str(info.value)


def test_another_account_cannot_generate_or_list_for_this_run(database_url):
    run_id = _seed(database_url)
    save_profile(BOB, "Main Profile", copy.deepcopy(PROFILE), database_url=database_url)
    generator = CountingGenerator()

    with pytest.raises(PrepNotFound):
        generate_prep(BOB, run_id, generator, database_url=database_url)
    assert generator.calls == 0
    assert list_preps(BOB, run_id, database_url=database_url) == []


def test_analysis_without_breakdown_is_refused_without_a_call(database_url):
    run_id = _seed(database_url, breakdown=False)
    generator = CountingGenerator()

    with pytest.raises(PrepError, match="ran before F2b"):
        generate_prep(ALICE, run_id, generator, database_url=database_url)
    assert generator.calls == 0


def test_model_input_contains_no_contact_details(database_url):
    run_id = _seed(database_url)
    contact = {"name": "Ada Lovelace", "email": "ada@example.com", "phone": "+60 12-345 6789"}
    save_profile(ALICE, "Main Profile", {**copy.deepcopy(PROFILE), "contact": contact}, database_url=database_url)
    seen: list[str] = []

    def spy(prompt: str, prep_input: dict) -> str:
        seen.append(prompt)
        return mock_generate(prompt, prep_input)

    generate_prep(ALICE, run_id, spy, database_url=database_url)

    for value in contact.values():
        assert value not in seen[0]


def test_mock_generator_gives_a_valid_set_for_the_sample_profile(database_url):
    run_id = _seed(database_url)

    row = generate_prep(ALICE, run_id, CountingGenerator(), database_url=database_url)["row"]

    questions = row["content"]["questions"]
    assert 5 <= len(questions) <= 12
    assert row["model"] == "mock"
