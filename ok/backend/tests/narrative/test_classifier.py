"""Tests for query complexity classifier."""


from src.narrative.classifier import (
    classify_query_complexity,
    get_mode_params,
    resolve_response_mode,
)


class TestClassifyQueryComplexity:
    """Tests for the heuristic-based query classifier."""

    def test_who_question_short_returns_quick(self) -> None:
        assert classify_query_complexity("Who leads the Claims team?") == "quick"

    def test_what_question_short_returns_quick(self) -> None:
        assert classify_query_complexity("What is Project Atlas?") == "quick"

    def test_when_question_short_returns_quick(self) -> None:
        assert classify_query_complexity("When did we launch the new system?") == "quick"

    def test_where_question_short_returns_quick(self) -> None:
        assert classify_query_complexity("Where is the design doc?") == "quick"

    def test_who_question_long_returns_deep(self) -> None:
        # Long who question (>20 words) -> deep
        query = "Who was involved in the restructuring of the risk assessment models and what were the key decisions they made throughout the process?"
        assert classify_query_complexity(query) == "deep"

    def test_why_question_returns_deep(self) -> None:
        assert classify_query_complexity("Why did we restructure the risk models?") == "deep"

    def test_how_question_returns_deep(self) -> None:
        assert classify_query_complexity("How did the claims process evolve?") == "deep"

    def test_explain_keyword_returns_deep(self) -> None:
        assert classify_query_complexity("Explain the decision behind Project Atlas") == "deep"

    def test_timeline_keyword_returns_deep(self) -> None:
        assert classify_query_complexity("Show me the timeline of changes") == "deep"

    def test_history_keyword_returns_deep(self) -> None:
        assert classify_query_complexity("Tell me the history of the vendor evaluation") == "deep"

    def test_compare_keyword_returns_deep(self) -> None:
        assert classify_query_complexity("Compare the old and new approaches") == "deep"

    def test_generic_short_query_returns_standard(self) -> None:
        assert classify_query_complexity("Tell me about the claims team meeting") == "standard"

    def test_moderate_length_query_returns_standard(self) -> None:
        assert classify_query_complexity("Can you summarize the last quarterly review?") == "standard"

    def test_empty_query_returns_standard(self) -> None:
        assert classify_query_complexity("") == "standard"

    def test_single_word_returns_standard(self) -> None:
        assert classify_query_complexity("Atlas") == "standard"

    def test_very_long_query_returns_deep(self) -> None:
        query = " ".join(["word"] * 25)
        assert classify_query_complexity(query) == "deep"

    def test_case_insensitive_who(self) -> None:
        assert classify_query_complexity("WHO leads the team?") == "quick"

    def test_case_insensitive_why(self) -> None:
        assert classify_query_complexity("WHY did this happen?") == "deep"


class TestGetModeParams:
    """Tests for mode parameter lookup."""

    def test_quick_params(self) -> None:
        params = get_mode_params("quick")
        assert params["top_k"] == 10
        assert params["max_hops"] == 1
        assert params["max_tokens"] == 512

    def test_standard_params(self) -> None:
        params = get_mode_params("standard")
        assert params["top_k"] == 25
        assert params["max_hops"] == 2
        assert params["max_tokens"] == 2048

    def test_deep_params(self) -> None:
        params = get_mode_params("deep")
        assert params["top_k"] == 50
        assert params["max_hops"] == 3
        assert params["max_tokens"] == 4096

    def test_all_modes_have_params(self) -> None:
        for mode in ("quick", "standard", "deep"):
            params = get_mode_params(mode)
            assert "top_k" in params
            assert "max_hops" in params
            assert "max_tokens" in params


class TestResolveResponseMode:
    """Tests for mode resolution with explicit override."""

    def test_explicit_quick_overrides(self) -> None:
        # Even with a "why" question, explicit quick wins
        assert resolve_response_mode("quick", "Why did this happen?") == "quick"

    def test_explicit_deep_overrides(self) -> None:
        assert resolve_response_mode("deep", "Who leads?") == "deep"

    def test_explicit_standard_overrides(self) -> None:
        assert resolve_response_mode("standard", "Why did this happen?") == "standard"

    def test_none_falls_through_to_auto(self) -> None:
        assert resolve_response_mode(None, "Who leads the team?") == "quick"
        assert resolve_response_mode(None, "Why did we restructure?") == "deep"
        assert resolve_response_mode(None, "Tell me about the meeting") == "standard"

    def test_invalid_mode_falls_through_to_auto(self) -> None:
        assert resolve_response_mode("invalid", "Who leads?") == "quick"
