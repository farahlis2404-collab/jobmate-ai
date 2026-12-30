"""ReAct loop tests with a scripted LLM. No network calls: every model reply is written in the test."""

import json
from types import SimpleNamespace

from src.agents.react_agent import ReActAgent
from src.db.stores import DbApplicationStore
from src.tools import react_tools
from src.tools.application_tracker import ApplicationTracker

OWNER = "loop-owner@example.com"


class ScriptedLLM:
    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []

    def generate_text(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if not self.replies:
            raise AssertionError("The agent asked the model more times than the test expected.")
        return self.replies.pop(0)


def _call(action, action_input=None, thought="checking"):
    return json.dumps({"thought": thought, "action": action, "action_input": action_input or {}})


def _final(answer):
    return json.dumps({"final_answer": answer})


def _analysis_result():
    parsed_jd = SimpleNamespace(company="AcmeCo", role="Data Analyst")
    match_result = SimpleNamespace(
        match_score=0.74,
        strengths=["Python", "SQL", "Excel", "Extra"],
        gaps=["Spark", "Airflow", "dbt", "Extra"],
    )
    return {"application_id": "acmeco-analyst-1", "parsed_jd": parsed_jd, "match_result": match_result}


def test_model_can_answer_on_the_first_step():
    llm = ScriptedLLM([_final("Looks like a fit.")])

    result = ReActAgent(llm, max_steps=3).run("Is this a fit?")

    assert result["final_answer"] == "Looks like a fit."
    assert result["steps_used"] == 1
    assert result["observations"] == []
    assert result["completed_actions"] == []


def test_successful_tool_call_is_recorded_and_summarised(monkeypatch):
    monkeypatch.setattr(react_tools, "run_job_analysis", lambda **kwargs: _analysis_result())
    llm = ScriptedLLM([_call("analyze_job", {"save_application": False}), _final("Done.")])

    result = ReActAgent(llm, max_steps=3).run("Analyze it")

    observation = result["observations"][0]
    assert observation["status"] == "success"
    assert observation["observation"]["company"] == "AcmeCo"
    assert observation["observation"]["match_score"] == 0.74
    assert observation["observation"]["strengths"] == ["Python", "SQL", "Excel"]
    assert observation["observation"]["gaps"] == ["Spark", "Airflow", "dbt"]
    assert result["completed_actions"] == ["analyze_job"]


def test_unknown_tool_is_reported_back_to_the_model_and_the_loop_continues():
    llm = ScriptedLLM([_call("send_email"), _final("Recovered.")])

    result = ReActAgent(llm, max_steps=3).run("Do something")

    observation = result["observations"][0]
    assert observation["status"] == "failed"
    assert "Unknown tool requested: send_email" in observation["observation"]["error"]
    assert "analyze_job" in observation["observation"]["available_tools"]
    assert result["final_answer"] == "Recovered."


def test_invalid_tool_arguments_fail_without_calling_the_tool(monkeypatch):
    called = []
    monkeypatch.setattr(react_tools, "run_application_memory_query", lambda **kwargs: called.append(kwargs))
    llm = ScriptedLLM([_call("ask_memory", {"query": ""}), _final("Asked for a query.")])

    result = ReActAgent(llm, max_steps=3).run("Search")

    assert called == []
    assert result["observations"][0]["observation"]["error"].startswith("ask_memory requires")


def test_tool_exception_is_caught_and_reported_as_failed(monkeypatch):
    def broken(**kwargs):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(react_tools, "run_job_analysis", broken)
    llm = ScriptedLLM([_call("analyze_job"), _final("Could not analyze.")])

    result = ReActAgent(llm, max_steps=3).run("Analyze")

    assert result["observations"][0]["status"] == "failed"
    assert result["observations"][0]["observation"] == {"error": "disk on fire"}
    assert result["completed_actions"] == []


def test_invalid_json_with_no_observations_stops_with_a_parse_error():
    llm = ScriptedLLM(["this is not json"])

    result = ReActAgent(llm, max_steps=3).run("Anything")

    assert result["stopped_reason"] == "parse_error_no_observations"
    assert result["final_answer"] == "The agent failed to parse the LLM decision."
    assert result["raw_response"] == "this is not json"


def test_invalid_json_after_a_tool_step_asks_for_a_plain_answer_from_observations():
    llm = ScriptedLLM([
        _call("list_applications"),
        "garbled reply",
        "Plain-text summary from observations.",
    ])
    store = DbApplicationStore(OWNER)
    ApplicationTracker(store).add_application({
        "id": "x-1", "company": "ListCo", "role": "Intern", "status": "applied", "match_score": 0.5,
        "notes": [], "created_at": "2026-12-01 10:00:00", "updated_at": "2026-12-01 10:00:00",
    })
    agent = ReActAgent(llm, max_steps=3, runtime_context={"tracker_store": store})

    result = agent.run("Summarise my applications")

    assert result["stopped_reason"] == "parse_error_fallback_answer"
    assert result["final_answer"] == "Plain-text summary from observations."
    assert result["steps_used"] == 2
    assert "ListCo" in llm.prompts[-1]


def test_reaching_the_step_limit_asks_for_a_partial_answer(monkeypatch):
    monkeypatch.setattr(react_tools, "run_job_analysis", lambda **kwargs: _analysis_result())
    llm = ScriptedLLM([
        _call("analyze_job"),
        _call("analyze_job"),
        "Partial answer: analysis done, saving not confirmed.",
    ])

    result = ReActAgent(llm, max_steps=2).run("Analyze twice")

    assert result["stopped_reason"] == "max_steps_reached"
    assert result["steps_used"] == 2
    assert result["final_answer"].startswith("Partial answer")


def test_prompt_contains_the_request_and_runtime_defaults():
    llm = ScriptedLLM([_final("ok")])
    agent = ReActAgent(llm, max_steps=1, runtime_context={"default_retrieval_mode": "keyword"})

    agent.run("Find my best match")

    assert "Find my best match" in llm.prompts[0]
    assert "keyword" in llm.prompts[0]
    assert "No previous observations." in llm.prompts[0]
