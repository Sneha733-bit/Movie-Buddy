"""Phase 5 Groq generation & grounding unit tests."""

from types import SimpleNamespace
from src.llm_groq import (
    GROQ_MODEL,
    MAX_TOKENS,
    SYSTEM_PROMPT,
    TEMPERATURE,
    generate_recommendation_response,
)
from src.retriever import retrieve_titles


class _MockCompletions:
    def __init__(self, reply: str):
        self._reply = reply
        self.last_kwargs = None

    def create(self, **kwargs):
        self.last_kwargs = kwargs
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self._reply))]
        )


class _MockGroqClient:
    def __init__(self, reply: str):
        self.chat = SimpleNamespace(completions=_MockCompletions(reply))


def test_model_and_prompt_config():
    assert GROQ_MODEL == "openai/gpt-oss-20b"
    assert TEMPERATURE == 0.2
    assert MAX_TOKENS == 500
    assert "RETRIEVED_TITLES" in SYSTEM_PROMPT
    assert "NO SPOILERS" in SYSTEM_PROMPT


def test_scenario_1_matching_query_with_mock_groq():
    ret = retrieve_titles(
        "feel-good comedy about friends or family",
        filters={"type": "Movie", "language": "Hindi", "max_runtime_min": 150},
        n_results=5,
    )
    mock_client = _MockGroqClient("1. Cocktail (2012) - Great match!")
    out = generate_recommendation_response("Hindi comedy", ret, client=mock_client)
    assert out["used_fallback"] is False
    assert out["model"] == "openai/gpt-oss-20b"
    assert out["temperature"] == 0.2
    assert out["max_tokens"] == 500
    assert "Cocktail" in out["response"]


def test_scenario_2_zero_match_fallback():
    ret = retrieve_titles(
        "light comedy",
        filters={
            "type": "Movie",
            "language": "Kannada",
            "free_to_watch": True,
            "max_runtime_min": 60,
            "platform_group": "Netflix",
        },
        n_results=5,
    )
    out = generate_recommendation_response("Kannada free comedy", ret, client=None)
    assert "No titles" in out["response"]
    assert "Relax" in out["response"]

