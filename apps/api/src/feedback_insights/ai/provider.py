"""The provider interface, and the one way every caller runs it.

A provider tags a batch of items. The worker (A5b) and the eval both go through
`tag_items`, so both mask the same way and batch the same way; the eval's numbers
then describe what the worker really does.
"""

import logging
from collections.abc import Iterator, Sequence
from typing import Protocol

from feedback_insights.ai.masking import mask_pii
from feedback_insights.ai.schema import BatchResult, ItemIn
from feedback_insights.settings import AiSettings

logger = logging.getLogger("ai")


class ProviderError(Exception):
    """A whole batch failed (the service is down, throttling did not end). The
    caller retries the batch later; a single bad item is a BatchResult error."""


class Provider(Protocol):
    # Stored with every tag, so a reprocessing (A7) can pick exactly the items a
    # given model and prompt tagged.
    @property
    def model_id(self) -> str: ...

    @property
    def prompt_version(self) -> str: ...

    def tag(self, items: Sequence[ItemIn]) -> BatchResult:
        """Tag at most one batch. Raises ProviderError when the batch as a whole failed."""
        ...


def make_provider(settings: AiSettings) -> Provider:
    # Imported here: the Bedrock provider (A6) will pull in boto3, which the fake
    # provider and the tests that use it do not need.
    from feedback_insights.ai.fake import FakeProvider

    match settings.ai_provider:
        case "fake":
            return FakeProvider()


def log_masking(settings: AiSettings) -> None:
    """Say at start when texts leave unmasked: that must be a visible choice."""
    if not settings.mask_pii:
        logger.warning("masking is off: texts go to the provider with e-mails and phone numbers")


def _chunks(items: Sequence[ItemIn], size: int) -> Iterator[Sequence[ItemIn]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def tag_items(
    provider: Provider, items: Sequence[ItemIn], *, batch_size: int, mask: bool
) -> BatchResult:
    """Mask, split into batches, tag. A batch that raises ProviderError turns
    into an error for each of its items; the other batches still run."""
    if mask:
        items = [item.model_copy(update={"text": mask_pii(item.text)}) for item in items]
    result = BatchResult()
    for batch in _chunks(items, batch_size):
        try:
            result.merge(provider.tag(batch))
        except ProviderError as exc:
            logger.warning("batch failed", extra={"size": len(batch), "error": str(exc)})
            result.errors.update({item.id: f"batch failed: {exc}" for item in batch})
    return result
