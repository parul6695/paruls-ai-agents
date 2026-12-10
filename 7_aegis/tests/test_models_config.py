"""Model plumbing: swapping models must be config-only and fail safe."""
from types import SimpleNamespace

import pytest

from aegis import llm
from aegis.observability import cost


class FakeCompletions:
    """Records calls; optionally rejects `temperature` like newer reasoning models do."""

    def __init__(self, reject_temperature=False, error="Unsupported value: 'temperature' does not support 0.2"):
        self.reject_temperature = reject_temperature
        self.error = error
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.reject_temperature and "temperature" in kwargs:
            raise ValueError(self.error)
        return "ok"


def _client(completions):
    return SimpleNamespace(chat=SimpleNamespace(completions=completions))


@pytest.fixture(autouse=True)
def _reset_temperature_memory():
    llm._NO_TEMPERATURE.clear()
    yield
    llm._NO_TEMPERATURE.clear()


def test_temperature_is_sent_to_models_that_accept_it():
    c = FakeCompletions()
    assert llm.chat_completion(_client(c), model="m", temperature=0.2, messages=[]) == "ok"
    assert c.calls == [{"model": "m", "temperature": 0.2, "messages": []}]


def test_model_rejecting_temperature_is_retried_then_remembered():
    c = FakeCompletions(reject_temperature=True)
    assert llm.chat_completion(_client(c), model="reasoner", temperature=0.2, messages=[]) == "ok"
    assert len(c.calls) == 2 and "temperature" not in c.calls[1]
    # Second call skips the doomed attempt entirely.
    llm.chat_completion(_client(c), model="reasoner", temperature=0.2, messages=[])
    assert len(c.calls) == 3 and "temperature" not in c.calls[2]


def test_unrelated_errors_are_not_swallowed():
    c = FakeCompletions(reject_temperature=True, error="rate limit exceeded")
    with pytest.raises(ValueError, match="rate limit"):
        llm.chat_completion(_client(c), model="m", temperature=0, messages=[])


def test_no_call_site_bypasses_the_wrapper():
    from pathlib import Path

    pkg = Path(llm.__file__).parent
    offenders = [
        str(p.relative_to(pkg))
        for p in pkg.rglob("*.py")
        if p.name != "llm.py" and "chat.completions.create(" in p.read_text()
    ]
    assert offenders == [], f"call chat_completion() instead in: {offenders}"


def test_known_model_is_priced_with_or_without_provider_prefix():
    assert cost.is_priced("gpt-4o-mini")
    assert cost.price("openai/gpt-4o-mini", 1_000_000, 0) == cost.price("gpt-4o-mini", 1_000_000, 0) > 0


def test_unknown_model_is_flagged_unpriced_not_silently_free(monkeypatch, tmp_path):
    monkeypatch.setattr(cost, "_LLM_CALLS_FILE", tmp_path / "calls.jsonl")
    usage = SimpleNamespace(prompt_tokens=1000, completion_tokens=500)
    cost.log_llm_call("t", "brand-new-model", usage)
    cost.log_llm_call("t", "gpt-4o-mini", usage)
    assert cost.unpriced_calls() == 1
    [unknown, known] = cost.read_llm_calls()
    assert unknown["priced"] is False and known["priced"] is True


def test_crew_model_comes_from_config_not_yaml(monkeypatch):
    from pathlib import Path

    # CrewAI's LLM validates that a key exists at construction (no call is made).
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-used")

    from aegis.config import CREW_MODEL
    from aegis.crew import finance_crew

    yaml_text = (Path(finance_crew.__file__).parent / "config" / "agents.yaml").read_text()
    assert "llm:" not in yaml_text
    assert finance_crew.crew_llm().model.endswith(CREW_MODEL.split("/", 1)[-1])


def test_judge_records_whether_it_graded_its_own_model(monkeypatch):
    from aegis.eval import metrics

    class FakeClient:
        def __init__(self):
            self.chat = SimpleNamespace(completions=self)

        def create(self, **kwargs):
            msg = SimpleNamespace(content='{"score": 4, "rationale": "fine"}')
            return SimpleNamespace(choices=[SimpleNamespace(message=msg)], usage=None)

    monkeypatch.setattr(metrics, "get_client", lambda: FakeClient())
    monkeypatch.setattr(metrics, "JUDGE_MODEL", "judge-x")
    monkeypatch.setattr(metrics, "SMART_MODEL", "writer-y")
    monkeypatch.setattr(metrics, "log_llm_call", lambda *a, **k: 0.0)
    out = metrics.llm_judge_summary("You could save $5.", [])
    assert out["score"] == 4 and out["judge_model"] == "judge-x" and out["self_judged"] is False
