from client import GitHubClient
from port_ocean.context.ocean import ocean


def create_github_client() -> GitHubClient:
    return GitHubClient(
        github_token=ocean.integration_config.get("github_token", ""),
        organization=ocean.integration_config.get("organization"),
    )