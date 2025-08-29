import asyncio
from typing import Any, AsyncGenerator, List

import httpx
import pytest
from unittest.mock import AsyncMock, MagicMock, patch, ANY

from client import GitHubClient


# ------------------------
# Fixtures
# ------------------------
@pytest.fixture
def github_client() -> GitHubClient:
    """Create a GitHubClient configured for tests."""
    return GitHubClient(github_token="test-token", organization="test-org")


# ------------------------
# GitHubClient tests
# ------------------------
class TestGitHubClient:
    """Tests for the GitHub client helper functions (network + pagination)."""

    @pytest.mark.asyncio
    async def test_send_api_request_success(self, github_client: GitHubClient) -> None:
        """_send_api_request should return parsed JSON when response is 200."""
        with patch.object(github_client.client, "request", new_callable=AsyncMock) as mock_request:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"ok": True}
            mock_request.return_value = mock_response

            result = await github_client._send_api_request("GET", "https://api.github.com/test")

            assert result == {"ok": True}

    @pytest.mark.asyncio
    async def test_send_api_request_raises_on_non_200(self, github_client: GitHubClient) -> None:
        """_send_api_request should raise for non-200 responses (unless handled)."""
        with patch.object(github_client.client, "request", new_callable=AsyncMock) as mock_request:
            mock_response = MagicMock()
            mock_response.status_code = 404
            mock_response.json.return_value = {"message": "not found"}
            # Simulate raise_for_status() raising an httpx.HTTPStatusError if client code calls it
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Not Found", request=MagicMock(), response=mock_response
            )
            mock_request.return_value = mock_response

            with pytest.raises(Exception):
                await github_client._send_api_request("GET", "https://api.github.com/notfound")

            mock_request.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_api_request_rate_limit_retries(self, github_client: GitHubClient) -> None:
        """
        When GitHub returns 429 (rate limited), client should retry after sleeping.
        This test verifies the client calls request multiple times in that case.
        """
        with patch.object(github_client.client, "request", new_callable=AsyncMock) as mock_request:
            # First response: rate limited
            rate_limited = MagicMock()
            rate_limited.status_code = 429
            rate_limited.headers = {"X-RateLimit-Reset": "1"}
            rate_limited.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Rate limited", request=MagicMock(), response=rate_limited
            )

            # Second response: success
            success = MagicMock()
            success.status_code = 200
            success.json.return_value = {"ok": "after-retry"}

            mock_request.side_effect = [rate_limited, success]

            # Patch asyncio.sleep so the test doesn't actually sleep
            with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
                result = await github_client._send_api_request("GET", "https://api.github.com/rate")

            # Ensure request was attempted twice (initial + retry)
            assert mock_request.call_count == 2
            assert result == {"ok": "after-retry"}
            mock_sleep.assert_awaited()

    @pytest.mark.asyncio
    async def test_get_all_repositories_pagination(self, github_client: GitHubClient) -> None:
        """
        get_all_repositories should iterate through paginated results returned by _send_api_request.
        We simulate two pages: first with items, second empty to end pagination.
        """
        page1: List[dict[str, Any]] = [{"id": 1, "name": "repo1"}, {"id": 2, "name": "repo2"}]
        page2: List[dict[str, Any]] = []

        with patch.object(github_client, "_send_api_request", new_callable=AsyncMock) as mock_send:
            mock_send.side_effect = [page1, page2]

            collected: List[dict[str, Any]] = []
            async for batch in github_client.get_all_repositories():
                collected.extend(batch)

            assert len(collected) == 2
            assert collected[0]["name"] == "repo1"


