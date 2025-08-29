from unittest.mock import MagicMock, AsyncMock
import pytest

from port_ocean.context.ocean import (
    initialize_port_ocean_context,
    PortOceanContextAlreadyInitializedError,
)


@pytest.fixture(autouse=True)
def mock_ocean_context() -> None:
    """
    Initialize a mocked PortOcean context so code that uses the LocalProxy
    http client or ocean.config won't raise PortOceanContextNotFoundError
    during tests.
    """
    try:
        mock_ocean_app = MagicMock()
        # Minimal config entries used by port_ocean utilities and clients
        mock_ocean_app.config = MagicMock()
        mock_ocean_app.config.client_timeout = 10
        mock_ocean_app.config.oauth_access_token_file_path = None

        # If your code expects integration.config to be a dict, provide it:
        mock_ocean_app.config.integration = MagicMock()
        mock_ocean_app.config.integration.config = {
            "jira_host": "https://getport.atlassian.net",
            "atlassian_user_email": "jira@atlassian.net",
            "atlassian_user_token": "asdf",
            "atlassian_organisation_id": "asdf",
        }

        # Other attributes sometimes used by port-ocean code
        mock_ocean_app.integration_router = MagicMock()
        mock_ocean_app.port_client = MagicMock()
        mock_ocean_app.cache_provider = AsyncMock()
        mock_ocean_app.load_external_oauth_access_token = MagicMock(return_value=None)
        mock_ocean_app.cache_provider.get.return_value = None

        initialize_port_ocean_context(mock_ocean_app)
    except PortOceanContextAlreadyInitializedError:
        # If already initialized (e.g. running under xdist or repeated import), ignore
        pass
