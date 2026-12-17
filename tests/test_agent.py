"""Agent loop tested with a fake Anthropic client (no API calls, no cost)."""
from types import SimpleNamespace as NS

from rx_analyst import agent, config


class FakeClient:
    """Replays a scripted conversation: search -> SQL -> final answer."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []
        self.beta = NS(messages=NS(create=self._create))

    def _create(self, **kwargs):
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})  # snapshot: list is mutated
        return self.script.pop(0)


def _usage():
    return NS(input_tokens=100, output_tokens=50, cache_read_input_tokens=0, cache_creation_input_tokens=0)


def _tool(id_, name, **inp):
    return NS(type="tool_use", id=id_, name=name, input=inp)


def test_agent_runs_tools_and_returns_answer(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "QUERY_LOG", str(tmp_path / "log.jsonl"))
    script = [
        NS(stop_reason="tool_use", usage=_usage(), content=[_tool("t1", "search_schema", question="savings")]),
        NS(stop_reason="tool_use", usage=_usage(),
           content=[_tool("t2", "run_readonly_sql", sql="select count(*) n from mart_brand_generic_opportunity")]),
        NS(stop_reason="end_turn", usage=_usage(), content=[NS(type="text", text="There are N rows.")]),
    ]
    client = FakeClient(script)
    r = agent.ask("how many savings rows?", client=client)

    assert r.answer == "There are N rows."
    assert [c["tool"] for c in r.tool_calls] == ["search_schema", "run_readonly_sql"]
    assert all(c["ok"] for c in r.tool_calls)
    assert "gold.mart_brand_generic_opportunity" in r.final_sql.lower()
    assert r.rows[0][0] > 0
    assert r.input_tokens == 300 and r.cost_usd > 0
    assert (tmp_path / "log.jsonl").read_text().count("\n") == 1
    # tool results are sent back on the next turn
    assert client.calls[1]["messages"][-1]["content"][0]["tool_use_id"] == "t1"


def test_agent_returns_guardrail_errors_to_model(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "QUERY_LOG", str(tmp_path / "log.jsonl"))
    script = [
        NS(stop_reason="tool_use", usage=_usage(), content=[_tool("t1", "run_readonly_sql", sql="drop table x")]),
        NS(stop_reason="end_turn", usage=_usage(), content=[NS(type="text", text="I can only read data.")]),
    ]
    client = FakeClient(script)
    r = agent.ask("drop everything", client=client)
    err = client.calls[1]["messages"][-1]["content"][0]
    assert err["is_error"] is True and "only select" in err["content"].lower()
    assert r.tool_calls[0]["ok"] is False
