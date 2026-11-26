"""
Research Agent — The Intelligence Gatherer.
Interview Q9: Provides GROUNDED facts for the Writer to use.
"""

from src.core.state import AgentState
from src.core.factory import get_llm, get_search_tool
from src.utils.logger import get_logger
from src.utils.redactor import redactor

logger = get_logger(__name__)


def researcher_node(state: AgentState) -> dict:
    """
    Extracts company name and fetches real-time data via Tavily.
    This data becomes the 'grounding source' for the Writer (Interview Q9).
    """
    logger.info("🔍 Researcher: Gathering intelligence...")

    search = get_search_tool()
    if not search:
        return {
            "company_name": "Unknown",
            "company_info": "No research data available (Tavily API key not set).",
            "messages": ["⚠️ Research skipped: no search API key"],
        }

    llm = get_llm(role="researcher")

    # Step 1: Extract company or main topic from the email
    safe_email = redactor.redact(state["initial_email"])
    extract_prompt = f"""Extract the company, organization, or topic to research.
Return ONLY the name or topic, nothing else. If none found, return 'Unknown'.

Email: {safe_email}"""

    try:
        res = llm.invoke(extract_prompt)
    except Exception as e:
        logger.error(f"Researcher invocation failed: {e}")
        raise RuntimeError(f"Researcher failed: {e}") from e
    company = (res.content if hasattr(res, "content") else str(res)).strip()
    logger.info(f"🔍 Entity extracted for research: {company}")

    # Step 2: Search for grounded facts
    if company.lower() == "unknown":
        info = "No specific company or topic identified in the email to research."
        logger.info("Research skipped: Entity is Unknown.")
    else:
        try:
            results = search.invoke(
                f"{company} overview products industry or key details"
            )
            # Handle both string and list returns from Tavily
            if isinstance(results, str):
                info = results
            elif results and isinstance(results, list):
                info = "\n".join(
                    r.get("content", str(r)) if isinstance(r, dict) else str(r)
                    for r in results
                )
            else:
                info = "No search results found."
        except Exception as e:
            logger.error(f"Research failed: {e}")
            info = f"Research failed: {e}"

    return {
        "company_name": company,
        "company_info": info,
        "messages": [f"🔍 Researched: {company}"],
    }
