from types import SimpleNamespace

import pytest

from src.db.stores import DbApplicationStore
from src.tools import react_tools
from src.tools.application_tracker import ApplicationTracker
from src.tools.react_tools import ToolExecutor, coerce_bool, validate_tool_args

OWNER = "agent-owner@example.com"


def _record(app_id, company):
    return {
        "id": app_id,
        "company": company,
        "role": "Analyst",
        "status": "applied",
        "match_score": 0.6,
        "notes": [],
        "created_at": "2026-12-01 10:00:00",
        "updated_at": "2026-12-01 10:00:00",
    }


@pytest.mark.parametrize("value, expected", [(True, True), (False, False), ("true", True), ("FALSE", False)])
def test_coerce_bool_accepts_bools_and_true_false_strings(value, expected):
    assert coerce_bool(value) is expected


def test_coerce_bool_rejects_other_values():
    with pytest.raises(ValueError):
        coerce_bool("yes")


def test_analyze_job_coerces_boolean_strings_from_the_llm():
    ok, args, error = validate_tool_args("analyze_job", {"save_application": "true", "use_mock_llm": "false"})

    assert ok is True and error is None
    assert args["save_application"] is True
    assert args["use_mock_llm"] is False


def test_analyze_job_rejects_a_non_boolean_flag():
    ok, _args, error = validate_tool_args("analyze_job", {"save_application": "maybe"})

    assert ok is False
    assert error == "save_application must be a boolean."


def test_ask_memory_requires_a_query():
    ok, _args, error = validate_tool_args("ask_memory", {"query": ""})

    assert ok is False
    assert "non-empty query" in error


def test_ask_memory_rejects_unknown_retrieval_mode():
    ok, _args, error = validate_tool_args("ask_memory", {"query": "x", "retrieval_mode": "magic"})

    assert ok is False
    assert "retrieval_mode" in error


def test_ask_memory_converts_top_k_to_int_and_rejects_bad_values():
    ok, args, _ = validate_tool_args("ask_memory", {"query": "x", "top_k": "5"})
    assert ok is True and args["top_k"] == 5

    ok, _args, error = validate_tool_args("ask_memory", {"query": "x", "top_k": "many"})
    assert ok is False and error == "top_k must be an integer."


def test_unknown_action_and_non_object_input_are_rejected():
    assert validate_tool_args("delete_everything", {})[0] is False
    ok, _args, error = validate_tool_args("list_applications", ["not", "a", "dict"])
    assert ok is False and error == "action_input must be a JSON object."


def test_registry_exposes_the_three_agent_tools():
    registry = ToolExecutor({}).get_tool_registry()

    assert set(registry) == {"analyze_job", "ask_memory", "list_applications"}


def test_missing_job_description_returns_an_error_without_running_analysis(tmp_path):
    executor = ToolExecutor({"default_jd_path": str(tmp_path / "nope.txt")})

    result = executor.analyze_job({})

    assert "Job description file not found" in result["error"]


def test_analyze_job_passes_the_account_store_and_ignores_llm_supplied_paths(tmp_path, monkeypatch):
    jd = tmp_path / "jd.txt"
    jd.write_text("Job text", encoding="utf-8")
    profile = tmp_path / "profile.json"
    profile.write_text("{}", encoding="utf-8")
    store = DbApplicationStore(OWNER)
    captured = {}

    def fake_analysis(**kwargs):
        captured.update(kwargs)
        return {"application_id": "x"}

    monkeypatch.setattr(react_tools, "run_job_analysis", fake_analysis)
    executor = ToolExecutor({"default_jd_path": str(jd), "default_profile_path": str(profile), "tracker_store": store})

    result = executor.analyze_job({"app_tracker_path": "/somewhere/else.json", "save_application": True})

    assert result == {"application_id": "x"}
    assert captured["app_tracker_path"] is store
    assert captured["save_application"] is True
    assert captured["verbose"] is False


def test_ask_memory_cannot_redirect_to_a_file_when_a_store_is_set(monkeypatch):
    store = DbApplicationStore(OWNER)
    captured = {}

    def fake_memory(**kwargs):
        captured.update(kwargs)
        return {"answer": "ok", "retrieved_results": []}

    monkeypatch.setattr(react_tools, "run_application_memory_query", fake_memory)
    executor = ToolExecutor({"tracker_store": store})

    executor.ask_memory({"query": "vision", "app_tracker_path": "data/other.json"})

    assert captured["app_tracker_path"] is store
    assert captured["query"] == "vision"


def test_ask_memory_uses_a_json_path_only_when_it_exists(tmp_path, monkeypatch):
    real_file = tmp_path / "apps.json"
    real_file.write_text("[]", encoding="utf-8")
    captured = {}
    monkeypatch.setattr(
        react_tools,
        "run_application_memory_query",
        lambda **kwargs: captured.update(kwargs) or {"answer": "", "retrieved_results": []},
    )

    ToolExecutor({"default_tracker_path": "data/default.json"}).ask_memory({"query": "x", "app_tracker_path": str(real_file)})
    assert captured["app_tracker_path"] == str(real_file)

    ToolExecutor({"default_tracker_path": "data/default.json"}).ask_memory({"query": "x", "app_tracker_path": "missing.json"})
    assert captured["app_tracker_path"] == "data/default.json"


def test_list_applications_reads_the_account_store():
    store = DbApplicationStore(OWNER)
    ApplicationTracker(store).add_application(_record("a-1", "ListCo"))

    result = ToolExecutor({"tracker_store": store}).list_applications({})

    assert [app["company"] for app in result["applications"]] == ["ListCo"]
