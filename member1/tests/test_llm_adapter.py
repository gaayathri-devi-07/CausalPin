from member1.llm_adapter import BudgetExceeded, LLMAdapter


def test_live_cost_table_missing_fails_closed():
    adapter = LLMAdapter("live")
    adapter.model = "unknown-model"
    try:
        adapter.generate("test")
    except BudgetExceeded:
        assert True
    else:
        assert False


def test_tool_budget_fails_closed():
    adapter = LLMAdapter("replay")
    adapter.max_tool_calls = 1
    adapter.generate("one")
    try:
        adapter.generate("two")
    except BudgetExceeded:
        assert True
    else:
        assert False
