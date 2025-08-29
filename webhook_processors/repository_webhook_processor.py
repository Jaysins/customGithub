from loguru import logger

from port_ocean.core.handlers.port_app_config.models import ResourceConfig
from port_ocean.core.handlers.webhook.abstract_webhook_processor import AbstractWebhookProcessor
from port_ocean.core.handlers.webhook.webhook_event import (
    EventHeaders,
    EventPayload,
    WebhookEvent,
    WebhookEventRawResults,
)

from utils import ObjectKind
from initiate_client import create_github_client


class RepositoryWebhookProcessor(AbstractWebhookProcessor):
    async def should_process_event(self, event: WebhookEvent) -> bool:
        """Check if this is a repository event"""
        return event.payload.get("repository") is not None and event.headers.get("x-github-event") in ["repository",
                                                                                                       "push"]

    async def get_matching_kinds(self, event: WebhookEvent) -> list[str]:
        return [ObjectKind.REPOSITORY]

    async def authenticate(self, payload: EventPayload, headers: EventHeaders) -> bool:
        # GitHub webhook signature validation would go here
        # For now, return True for simplicity
        return True

    async def validate_payload(self, payload: EventPayload) -> bool:
        return payload.get("repository") is not None

    async def handle_event(
            self, payload: EventPayload, resource_config: ResourceConfig
    ) -> WebhookEventRawResults:
        action = payload.get("action", "")
        repository = payload.get("repository", {})

        logger.info(f"Processing repository webhook: action={action}, repo={repository.get('full_name')}")

        if action in ["deleted"]:
            # Repository was deleted
            return WebhookEventRawResults(
                updated_raw_results=[],
                deleted_raw_results=[repository]
            )
        else:
            # Repository was created, updated, or pushed to
            return WebhookEventRawResults(
                updated_raw_results=[repository],
                deleted_raw_results=[]
            )