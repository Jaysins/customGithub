from typing import cast
from datetime import datetime, timedelta
from loguru import logger

from port_ocean.context.ocean import ocean
from port_ocean.context.event import event
from port_ocean.core.ocean_types import ASYNC_GENERATOR_RESYNC_TYPE
from webhook_processors.repository_webhook_processor import RepositoryWebhookProcessor
from webhook_processors.pull_request_webhook_processor import PullRequestWebhookProcessor
from webhook_processors.issue_webhook_processor import IssueWebhookProcessor
from utils import ObjectKind
from integration import (
    PullRequestResourceConfig,
    IssueResourceConfig,
    FileResourceConfig
)
from initiate_client import create_github_client


@ocean.on_resync(ObjectKind.REPOSITORY)
async def on_resync_repositories(kind: str) -> ASYNC_GENERATOR_RESYNC_TYPE:
    logger.info("Starting repository resync")
    client = create_github_client()

    async for repositories in client.get_all_repositories():
        logger.info(f"Received batch of {len(repositories)} repositories")
        yield repositories


@ocean.on_resync(ObjectKind.PULL_REQUEST)
async def on_resync_pull_requests(kind: str) -> ASYNC_GENERATOR_RESYNC_TYPE:
    logger.info("Starting pull requests resync")
    client = create_github_client()

    # Get configuration
    selector = cast(PullRequestResourceConfig, event.resource_config).selector

    # Calculate date filter
    days_back = selector.days_back or 90
    since_date = (datetime.now() - timedelta(days=days_back)).isoformat()

    params = {
        "state": selector.state or "all",
        "since": since_date
    }

    # Get pull requests across all accessible repositories
    async for pull_requests in client.get_all_pull_requests(params):
        logger.info(f"Received batch of {len(pull_requests)} pull requests")
        yield pull_requests


@ocean.on_resync(ObjectKind.ISSUE)
async def on_resync_issues(kind: str) -> ASYNC_GENERATOR_RESYNC_TYPE:
    logger.info("Starting issues resync")
    client = create_github_client()

    # Get configuration
    selector = cast(IssueResourceConfig, event.resource_config).selector

    # Calculate date filter
    days_back = selector.days_back or 90
    since_date = (datetime.now() - timedelta(days=days_back)).isoformat()

    params = {
        "state": selector.state or "all",
        "since": since_date
    }

    # Get issues across all accessible repositories
    async for issues in client.get_all_issues(params):
        logger.info(f"Received batch of {len(issues)} issues")
        yield issues


@ocean.on_resync(ObjectKind.FILE)
async def on_resync_files(kind: str) -> ASYNC_GENERATOR_RESYNC_TYPE:
    logger.info("Starting files resync")
    client = create_github_client()

    # Get configuration
    selector = cast(FileResourceConfig, event.resource_config).selector
    file_patterns = selector.file_patterns or [".md", ".json", ".yaml", ".yml"]

    # Get files across all accessible repositories
    async for files in client.get_all_files(file_patterns):
        logger.info(f"Received batch of {len(files)} files")
        yield files

ocean.add_webhook_processor("/webhook", RepositoryWebhookProcessor)
ocean.add_webhook_processor("/webhook", PullRequestWebhookProcessor)
ocean.add_webhook_processor("/webhook", IssueWebhookProcessor)