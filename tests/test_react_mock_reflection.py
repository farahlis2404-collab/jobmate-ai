from src.workflows import react_workflow


class FakeReActAgent:
    def __init__(self, **kwargs):
        pass

    def run(self, user_request):
        return {"final_answer": "ok", "observations": [], "completed_actions": []}


class CapturingReflectionAgent:
    last_kwargs: dict = {}

    def __init__(self, **kwargs):
        CapturingReflectionAgent.last_kwargs = kwargs

    def reflect(self, **kwargs):
        return _PassingResult()


class _PassingResult:
    passed = True

    def model_dump(self):
        return {"passed": True}


def _run_with(monkeypatch, use_mock_llm: bool, use_langchain_reflection: bool) -> dict:
    monkeypatch.setattr(react_workflow, "ReActAgent", FakeReActAgent)
    monkeypatch.setattr(react_workflow, "ReflectionAgent", CapturingReflectionAgent)
    react_workflow.run_react_workflow(
        user_request="test",
        use_mock_llm=use_mock_llm,
        use_langchain_reflection=use_langchain_reflection,
        enable_reflection=True,
    )
    return CapturingReflectionAgent.last_kwargs


def test_mock_mode_never_uses_langchain_reflection(monkeypatch):
    kwargs = _run_with(monkeypatch, use_mock_llm=True, use_langchain_reflection=True)

    assert kwargs["use_langchain"] is False


def test_real_mode_keeps_langchain_reflection_when_enabled(monkeypatch, ):
    monkeypatch.setattr(react_workflow, "OpenAIClient", lambda: object())

    kwargs = _run_with(monkeypatch, use_mock_llm=False, use_langchain_reflection=True)

    assert kwargs["use_langchain"] is True
