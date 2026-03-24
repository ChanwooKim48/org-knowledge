"""Tests for depth-aware prompt templates."""


from src.narrative.prompts import (
    DEPTH_INSTRUCTIONS,
    NARRATIVE_SYSTEM_PROMPT,
    build_narrative_messages,
    build_system_prompt,
)


class TestBuildSystemPrompt:
    """Tests for depth-aware system prompt construction."""

    def test_quick_prepends_concise_instruction(self) -> None:
        prompt = build_system_prompt("quick")
        assert prompt.startswith("RESPONSE STYLE: Give a concise")
        assert NARRATIVE_SYSTEM_PROMPT in prompt

    def test_standard_prepends_thorough_instruction(self) -> None:
        prompt = build_system_prompt("standard")
        assert "thorough answer" in prompt
        assert NARRATIVE_SYSTEM_PROMPT in prompt

    def test_deep_prepends_comprehensive_instruction(self) -> None:
        prompt = build_system_prompt("deep")
        assert "comprehensive, in-depth analysis" in prompt
        assert NARRATIVE_SYSTEM_PROMPT in prompt

    def test_depth_instruction_before_base_prompt(self) -> None:
        for depth in ("quick", "standard", "deep"):
            prompt = build_system_prompt(depth)  # type: ignore[arg-type]
            depth_idx = prompt.index(DEPTH_INSTRUCTIONS[depth])
            base_idx = prompt.index("You are OK")
            assert depth_idx < base_idx

    def test_no_knowledge_instruction_present(self) -> None:
        prompt = build_system_prompt("standard")
        assert "I don't have context on" in prompt
        assert "Suggest specific people" in prompt


class TestBuildNarrativeMessages:
    """Tests for message construction with conversation history."""

    def test_single_message_without_history(self) -> None:
        messages = build_narrative_messages("Who leads?", "<context>test</context>")
        assert len(messages) == 1
        assert messages[0]["role"] == "user"
        assert "Who leads?" in messages[0]["content"]
        assert "<context>" in messages[0]["content"]

    def test_none_history_produces_single_message(self) -> None:
        messages = build_narrative_messages("query", "context", conversation_history=None)
        assert len(messages) == 1

    def test_empty_history_produces_single_message(self) -> None:
        messages = build_narrative_messages("query", "context", conversation_history=[])
        assert len(messages) == 1

    def test_history_prepended_before_current_query(self) -> None:
        history = [
            {"role": "user", "content": "First question"},
            {"role": "assistant", "content": "First answer"},
        ]
        messages = build_narrative_messages("Follow-up", "ctx", conversation_history=history)
        assert len(messages) == 3
        assert messages[0] == {"role": "user", "content": "First question"}
        assert messages[1] == {"role": "assistant", "content": "First answer"}
        assert messages[2]["role"] == "user"
        assert "Follow-up" in messages[2]["content"]

    def test_multiple_history_pairs(self) -> None:
        history = [
            {"role": "user", "content": "Q1"},
            {"role": "assistant", "content": "A1"},
            {"role": "user", "content": "Q2"},
            {"role": "assistant", "content": "A2"},
        ]
        messages = build_narrative_messages("Q3", "ctx", conversation_history=history)
        assert len(messages) == 5
        assert messages[4]["role"] == "user"
        assert "Q3" in messages[4]["content"]

    def test_current_query_has_context_isolation(self) -> None:
        messages = build_narrative_messages("test query", "<context>data</context>")
        assert "<user_content>" in messages[0]["content"]
        assert "</user_content>" in messages[0]["content"]
