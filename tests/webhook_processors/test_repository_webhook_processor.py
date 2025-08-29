import pytest
from unittest.mock import MagicMock
from webhook_processors.repository_webhook_processor import RepositoryWebhookProcessor
from port_ocean.core.handlers.webhook.webhook_event import WebhookEvent


# ------------------------
# RepositoryWebhookProcessor tests
# ------------------------
class TestRepositoryWebhookProcessor:
    """Tests for handling GitHub repository webhook events."""

    @pytest.mark.asyncio
    async def test_should_process_repository_event(self) -> None:
        """Repository event with repository payload should be processed."""
        event = WebhookEvent(
            trace_id="trace-1",
            payload={"repository": {"name": "my-repo"}},
            headers={"x-github-event": "repository"},
        )

        processor = RepositoryWebhookProcessor(event)
        assert await processor.should_process_event(event) is True

    @pytest.mark.asyncio
    async def test_should_not_process_other_event(self) -> None:
        """Non-repository GitHub events should be ignored by the repository processor."""
        event = WebhookEvent(
            trace_id="trace-2",
            payload={"issue": {"number": 1}},
            headers={"x-github-event": "issues"},
        )

        processor = RepositoryWebhookProcessor(event)
        assert await processor.should_process_event(event) is False

    @pytest.mark.asyncio
    async def test_handle_repository_deleted_returns_deleted_result(self) -> None:
        """When a repository is deleted, handler should return it in deleted_raw_results."""
        event = WebhookEvent(
            trace_id="trace-3",
            payload={
                "action": "deleted",
                "repository": {"id": 123, "name": "test-repo", "full_name": "owner/test-repo"},
            },
            headers={"x-github-event": "repository"},
        )

        processor = RepositoryWebhookProcessor(event)

        # The handler's signature in the sample returns a result object with updated_raw_results and deleted_raw_results.
        result = await processor.handle_event(event.payload, MagicMock())

        assert hasattr(result, "updated_raw_results")
        assert hasattr(result, "deleted_raw_results")
        assert len(result.updated_raw_results) == 0
        assert len(result.deleted_raw_results) == 1
        assert result.deleted_raw_results[0]["name"] == "test-repo"
