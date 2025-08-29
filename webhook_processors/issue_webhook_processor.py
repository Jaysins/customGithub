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


class IssueWebhookProcessor(AbstractWebhookProcessor):
    async def should_process_event(self, event: WebhookEvent) -> bool:
        """Check if this is an issue event (not a PR)"""
        return (
                event.headers.get("x-github-event") == "issues" and
                event.payload.get("issue", {}).get("pull_request") is None
        )

    async def get_matching_kinds(self, event: WebhookEvent) -> list[str]:
        return [ObjectKind.ISSUE]

    async def authenticate(self, payload: EventPayload, headers: EventHeaders) -> bool:
        return True

    async def validate_payload(self, payload: EventPayload) -> bool:
        issue = payload.get("issue", {})
        return issue is not None and issue.get("pull_request") is None

    async def handle_event(
            self, payload: EventPayload, resource_config: ResourceConfig
    ) -> WebhookEventRawResults:
        action = payload.get("action", "")
        issue = payload.get("issue", {})

        logger.info(f"Processing issue webhook: action={action}, Issue#{issue.get('number')}")

        if action in ["deleted"]:
            return WebhookEventRawResults(
                updated_raw_results=[],
                deleted_raw_results=[issue]
            )
        else:
            # Issue was opened, updated, closed, etc.
            return WebhookEventRawResults(
                updated_raw_results=[issue],
                deleted_raw_results=[]
            )