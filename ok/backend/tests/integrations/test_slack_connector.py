"""Tests for SlackConnector."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from src.integrations.connectors.slack import SlackConnector


@pytest.fixture
def connector():
    return SlackConnector()


@pytest.fixture
def mock_integration():
    """Create a mock integration with encrypted token and config."""
    integration = MagicMock()
    integration.id = "int_test123"
    integration.oauth_access_token = "encrypted_token"
    integration.config = {
        "team_id": "T123",
        "team_name": "Test",
        "channels": [
            {"id": "C001", "name": "general", "selected": True, "last_sync_ts": None},
            {"id": "C002", "name": "random", "selected": False, "last_sync_ts": None},
        ],
    }
    return integration


def _mock_slack_response(data):
    """Create a mock Slack API response."""
    mock = MagicMock()
    mock.get = MagicMock(side_effect=lambda k, default=None: data.get(k, default))
    mock.__getitem__ = MagicMock(side_effect=lambda k: data[k])
    return mock


class TestFetchChannels:
    async def test_fetches_channels(self, connector):
        """fetch_channels returns list of channels from Slack API."""
        mock_response = _mock_slack_response({
            "channels": [
                {"id": "C001", "name": "general", "num_members": 10},
                {"id": "C002", "name": "random", "num_members": 5},
            ],
            "response_metadata": {"next_cursor": ""},
        })

        with patch("src.integrations.connectors.slack.AsyncWebClient") as mock_client_cls:
            instance = mock_client_cls.return_value
            instance.conversations_list = AsyncMock(return_value=mock_response)
            channels = await connector.fetch_channels("xoxb-test-token")

        assert len(channels) == 2
        assert channels[0]["id"] == "C001"

    async def test_handles_pagination(self, connector):
        """fetch_channels handles paginated responses."""
        page1 = _mock_slack_response({
            "channels": [{"id": "C001", "name": "ch1"}],
            "response_metadata": {"next_cursor": "cursor_page2"},
        })
        page2 = _mock_slack_response({
            "channels": [{"id": "C002", "name": "ch2"}],
            "response_metadata": {"next_cursor": ""},
        })

        with patch("src.integrations.connectors.slack.AsyncWebClient") as mock_client_cls:
            instance = mock_client_cls.return_value
            instance.conversations_list = AsyncMock(side_effect=[page1, page2])
            channels = await connector.fetch_channels("xoxb-test")

        assert len(channels) == 2


class TestFetchMessages:
    async def test_fetches_messages(self, connector):
        """fetch_messages returns messages from a channel."""
        mock_response = _mock_slack_response({
            "messages": [
                {"user": "U001", "text": "Hello", "ts": "1234567890.123456"},
                {"user": "U002", "text": "World", "ts": "1234567891.123456"},
            ],
            "has_more": False,
            "response_metadata": {"next_cursor": ""},
        })

        with patch("src.integrations.connectors.slack.AsyncWebClient") as mock_client_cls:
            instance = mock_client_cls.return_value
            instance.conversations_history = AsyncMock(return_value=mock_response)
            messages = await connector.fetch_messages("xoxb-test", "C001", "0")

        assert len(messages) == 2
        assert messages[0]["text"] == "Hello"

    async def test_handles_pagination(self, connector):
        """fetch_messages paginates through all messages."""
        page1 = _mock_slack_response({
            "messages": [{"user": "U001", "text": "msg1", "ts": "1"}],
            "has_more": True,
            "response_metadata": {"next_cursor": "cursor2"},
        })
        page2 = _mock_slack_response({
            "messages": [{"user": "U002", "text": "msg2", "ts": "2"}],
            "has_more": False,
            "response_metadata": {"next_cursor": ""},
        })

        with patch("src.integrations.connectors.slack.AsyncWebClient") as mock_client_cls:
            instance = mock_client_cls.return_value
            instance.conversations_history = AsyncMock(side_effect=[page1, page2])
            messages = await connector.fetch_messages("xoxb-test", "C001", "0")

        assert len(messages) == 2


class TestFetchContent:
    async def test_fetches_content_from_selected_channels(self, connector, mock_integration):
        """fetch_content returns records only from selected channels."""
        mock_messages = [
            {"user": "U001", "text": "Hello team", "ts": "100.0"},
            {"user": "U002", "text": "Good morning", "ts": "101.0"},
        ]

        with (
            patch.object(connector, "fetch_messages", new_callable=AsyncMock, return_value=mock_messages),
            patch("src.integrations.connectors.slack.decrypt_token", return_value="xoxb-test"),
            patch("src.integrations.connectors.slack.asyncio") as mock_asyncio,
        ):
            mock_asyncio.sleep = AsyncMock()
            records = await connector.fetch_content(mock_integration)

        # Only C001 is selected, C002 is not
        assert len(records) == 1
        assert "Hello team" in records[0].content
        assert "Good morning" in records[0].content
        assert records[0].metadata["channel_id"] == "C001"
        assert records[0].metadata["message_count"] == 2

    async def test_returns_empty_when_no_token(self, connector):
        """Returns empty list when no access token."""
        mock_integration = MagicMock()
        mock_integration.oauth_access_token = None
        mock_integration.config = {"channels": []}
        mock_integration.id = "int_test"

        records = await connector.fetch_content(mock_integration)
        assert records == []

    async def test_updates_sync_cursor(self, connector, mock_integration):
        """fetch_content updates last_sync_ts in channel config."""
        mock_messages = [
            {"user": "U001", "text": "msg", "ts": "200.0"},
        ]

        with (
            patch.object(connector, "fetch_messages", new_callable=AsyncMock, return_value=mock_messages),
            patch("src.integrations.connectors.slack.decrypt_token", return_value="xoxb-test"),
            patch("src.integrations.connectors.slack.asyncio") as mock_asyncio,
        ):
            mock_asyncio.sleep = AsyncMock()
            await connector.fetch_content(mock_integration)

        # Check sync cursor was updated for selected channel C001
        selected_channel = mock_integration.config["channels"][0]
        assert selected_channel["last_sync_ts"] == "200.0"
