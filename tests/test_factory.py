from unittest.mock import MagicMock, patch

from src.config import settings
from src.core.factory import get_llm


def test_groq_only_skips_gemini(monkeypatch):
    monkeypatch.setattr(settings, "google_api_key", None)
    monkeypatch.setattr(settings, "groq_api_key", "groq-test")
    groq_llm = MagicMock()

    with patch("src.core.factory.ChatGroq", return_value=groq_llm) as groq:
        with patch("src.core.factory.ChatGoogleGenerativeAI") as gemini:
            llm = get_llm("writer")

    groq.assert_called_once()
    gemini.assert_not_called()
    assert llm is groq_llm


def test_gemini_with_groq_fallback(monkeypatch):
    monkeypatch.setattr(settings, "google_api_key", "google-test")
    monkeypatch.setattr(settings, "groq_api_key", "groq-test")
    primary = MagicMock()
    fallback = MagicMock()
    primary.with_fallbacks.return_value = "with-fallback"

    with patch("src.core.factory.ChatGoogleGenerativeAI", return_value=primary):
        with patch("src.core.factory.ChatGroq", return_value=fallback):
            llm = get_llm("router")

    primary.with_fallbacks.assert_called_once_with([fallback])
    assert llm == "with-fallback"
