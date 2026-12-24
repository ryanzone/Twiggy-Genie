"""Which AI company the app uses depends on which key is set."""

import pytest

from app.config import llm_settings


@pytest.mark.parametrize("env, key, host", [
    ({"GROQ_API_KEY": "g", "OPENROUTER_API_KEY": "o"}, "g", "api.groq.com"),
    ({"GEMINI_API_KEY": "m", "GROQ_API_KEY": "g"}, "m", "googleapis.com"),
    ({"OPENROUTER_API_KEY": "o"}, "o", "openrouter.ai"),
    ({"LLM_API_KEY": "x", "GROQ_API_KEY": "g"}, "x", "openrouter.ai"),  # explicit settings win
    ({}, "", "openrouter.ai"),
])
def test_provider_follows_the_key(env, key, host):
    api_key, base_url, models = llm_settings(env)
    assert api_key == key and host in base_url and models


def test_model_list_can_be_overridden():
    assert llm_settings({"GROQ_API_KEY": "g", "LLM_MODELS": " a , b "})[2] == ["a", "b"]
