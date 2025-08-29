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


class PullRequestWebhookProcessor(AbstractWebhookProcessor):
    async def should_process_event(self, event: WebhookEvent) -> bool:
        """Check if this is a pull request event"""
        return event.headers.get("x-github-event") == "pull_request"

    async def get_matching_kinds(self, event: WebhookEvent) -> list[str]:
        return [ObjectKind.PULL_REQUEST]

    async def authenticate(self, payload: EventPayload, headers: EventHeaders) -> bool:
        return True

    async def validate_payload(self, payload: EventPayload) -> bool:
        return payload.get("pull_request") is not None

    async def handle_event(
            self, payload: EventPayload, resource_config: ResourceConfig
    ) -> WebhookEventRawResults:
        action = payload.get("action", "")
        pull_request = payload.get("pull_request", {})

        logger.info(f"Processing PR webhook: action={action}, PR#{pull_request.get('number')}")

        if action in ["closed"] and not pull_request.get("merged"):
            # PR was closed without merging - could be deleted or just closed
            return WebhookEventRawResults(
                updated_raw_results=[pull_request],
                deleted_raw_results=[]
            )
        else:
            # PR was opened, updated, merged, etc.
            return WebhookEventRawResults(
                updated_raw_results=[pull_request],
                deleted_raw_results=[]
            )