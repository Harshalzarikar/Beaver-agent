"""
Production LLM Factory — Implements Model Routing.
Different models for different agent roles to optimize cost.
"""

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

try:
    from langchain_tavily import TavilySearchResults  # type: ignore[attr-defined]
except ImportError:
    from langchain_community.tools.tavily_search import TavilySearchResults
from src.config import settings
from src.utils.logger import get_logger

logger = get_logger(__name__)


def _with_schema(llm, structured_output):
    if not structured_output:
        return llm
    try:
        return llm.with_structured_output(structured_output)
    except Exception as e:
        logger.warning(f"Structured output config failed: {e}")
        return llm


def get_llm(role: str = "default", structured_output=None):
    """
    Factory that returns a model tuned for the agent's role.

    Gemini is used only when GOOGLE_API_KEY is set. A Groq-only
    configuration skips Gemini entirely so a missing Google key
    does not fail the call before fallback.
    """
    model_map = {
        "router": (settings.router_model, settings.router_temperature),
        "writer": (settings.writer_model, settings.writer_temperature),
        "verifier": (settings.verifier_model, settings.verifier_temperature),
        "researcher": (settings.researcher_model, settings.researcher_temperature),
    }

    model_name, temperature = model_map.get(role, (settings.router_model, 0.3))
    logger.info(f"LLM Factory → role={role}, model={model_name}, temp={temperature}")

    candidates = []

    if settings.google_api_key:
        gemini = ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=settings.google_api_key,
            temperature=temperature,
            max_retries=1,
        )
        candidates.append(_with_schema(gemini, structured_output))

    if settings.groq_api_key:
        groq = ChatGroq(
            model=settings.groq_fallback_model,
            groq_api_key=settings.groq_api_key,  # type: ignore[call-arg]
            temperature=temperature,
        )
        candidates.append(_with_schema(groq, structured_output))

    if not candidates:
        logger.warning(
            "No LLM API key configured. Building Gemini so the error is explicit."
        )
        gemini = ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=settings.google_api_key,
            temperature=temperature,
            max_retries=1,
        )
        return _with_schema(gemini, structured_output)

    primary, *fallbacks = candidates
    if fallbacks:
        return primary.with_fallbacks(fallbacks)
    return primary


def get_search_tool():
    """Returns configured Tavily search tool, or None if key is missing."""
    if not settings.tavily_api_key:
        logger.warning("Tavily API key not configured. Research will be skipped.")
        return None
    return TavilySearchResults(max_results=2, tavily_api_key=settings.tavily_api_key)
