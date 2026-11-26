"""
Integration test for the compiled LangGraph.

LLM and search calls are stubbed, but routing, the reflection loop,
and the append-only message log run through the real graph.
"""

from unittest.mock import MagicMock, patch

from src.agents.router import EmailClassification


def _llm(content):
    llm = MagicMock()
    response = MagicMock()
    response.content = content
    llm.invoke.return_value = response
    return llm


def test_lead_path_approves_and_keeps_trace():
    router_llm = MagicMock()
    router_llm.invoke.return_value = EmailClassification(
        category="Lead",
        sender_name="Sarah",
        reasoning="Buying intent",
    )
    search = MagicMock()
    search.invoke.return_value = [{"content": "Acme builds widgets."}]

    with patch("src.agents.router.get_llm", return_value=router_llm), patch(
        "src.agents.researcher.get_search_tool", return_value=search
    ), patch("src.agents.researcher.get_llm", return_value=_llm("Acme Corp")), patch(
        "src.agents.writer.get_llm", return_value=_llm("Thanks, let's talk.")
    ), patch(
        "src.agents.verifier.get_llm", return_value=_llm("APPROVE")
    ):
        from src.core.graph import graph

        result = graph.invoke(
            {"initial_email": "We want to buy from Acme Corp.", "messages": []},
            {"recursion_limit": 15},
        )

    assert result["category"] == "Lead"
    assert result["company_name"] == "Acme Corp"
    assert result["draft_email"] == "Thanks, let's talk."
    assert result["revision_count"] == 1
    assert any("classified" in msg for msg in result["messages"])
    assert any("APPROVED" in msg for msg in result["messages"])


def test_spam_path_stops_after_router():
    router_llm = MagicMock()
    router_llm.invoke.return_value = EmailClassification(
        category="Spam",
        sender_name="Unknown",
        reasoning="Unsolicited",
    )

    with patch("src.agents.router.get_llm", return_value=router_llm), patch(
        "src.agents.writer.get_llm"
    ) as writer:
        from src.core.graph import graph

        result = graph.invoke(
            {"initial_email": "Buy cheap watches", "messages": []},
            {"recursion_limit": 15},
        )

    writer.assert_not_called()
    assert result["category"] == "Spam"
