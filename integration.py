from typing import Literal, Optional
from pydantic import Field

from port_ocean.core.handlers.port_app_config.models import (
    PortAppConfig,
    ResourceConfig,
    Selector,
)
from port_ocean.core.integrations.base import BaseIntegration
from port_ocean.core.handlers.port_app_config.api import APIPortAppConfig


class PullRequestSelector(Selector):
    state: Optional[str] = Field(
        default="all",
        description="Filter pull requests by state: open, closed, or all",
    )
    days_back: Optional[int] = Field(
        default=90,
        description="Number of days to look back for pull requests (default: 90)",
    )


class IssueSelector(Selector):
    state: Optional[str] = Field(
        default="all",
        description="Filter issues by state: open, closed, or all"
    )
    days_back: Optional[int] = Field(
        default=90,
        description="Number of days to look back for issues (default: 90)",
    )


class FileSelector(Selector):
    file_patterns: Optional[list[str]] = Field(
        default=[".md", ".json", ".yaml", ".yml"],
        description="File patterns or extensions to include (e.g., ['.md', '.json', 'package.json'])",
    )


class PullRequestResourceConfig(ResourceConfig):
    kind: Literal["pull_request"]
    selector: PullRequestSelector


class IssueResourceConfig(ResourceConfig):
    kind: Literal["issue"]
    selector: IssueSelector


class FileResourceConfig(ResourceConfig):
    kind: Literal["file"]
    selector: FileSelector


class GitHubPortAppConfig(PortAppConfig):
    resources: list[
        PullRequestResourceConfig
        | IssueResourceConfig
        | FileResourceConfig
        | ResourceConfig
    ]


class GitHubIntegration(BaseIntegration):
    class AppConfigHandlerClass(APIPortAppConfig):
        CONFIG_CLASS = GitHubPortAppConfig
