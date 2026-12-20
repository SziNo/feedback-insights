"""What goes into a provider and what may come out of it.

One definition for every provider: the fake provider builds these objects, and the
Bedrock provider (A6) turns `ItemTags` into the JSON schema of its forced tool and
validates the model's answer with `parse_batch`. The values come from
vocabulary.py, so the model can only answer with a topic, sentiment or urgency that
the database's CHECK constraints accept.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from feedback_insights.vocabulary import Channel, Sentiment, TopicCode, Urgency

# The summary column is VARCHAR(300).
SUMMARY_MAX_CHARS = 300
MAX_TOPICS = 3


class ItemIn(BaseModel):
    """One item as a provider sees it.

    The star rating is left out on purpose: the mismatch list compares the stars
    with the sentiment read from the text, and a model that saw the stars would
    lean towards them and hide exactly the cases the list is for.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    # An opaque key that comes back with the tags: the database id in the worker,
    # the external_id in the eval.
    id: str
    # Already masked when masking is on.
    text: str
    channel: Channel
    product: str | None = None


class TopicTag(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: TopicCode
    # strict: a model must send a number, not the string "0.8".
    confidence: float = Field(ge=0, le=1, strict=True)


class Tags(BaseModel):
    """The tags of one item.

    Enums are parsed from their string values (that is what JSON holds); numbers
    and text are strict, so a wrong type is an error, not a silent conversion.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    sentiment: Sentiment
    sentiment_score: float = Field(ge=-1, le=1, strict=True)
    urgency: Urgency
    # Zero topics is allowed: "thanks, all good" is about none of them, and
    # forcing a topic would only make a wrong tag.
    topics: list[TopicTag] = Field(max_length=MAX_TOPICS)
    summary: str = Field(min_length=1, max_length=SUMMARY_MAX_CHARS, strict=True)

    @field_validator("topics")
    @classmethod
    def _unique_topics(cls, topics: list[TopicTag]) -> list[TopicTag]:
        # The link table's primary key is (feedback_id, topic_id): a topic twice
        # would fail the insert later, so it fails here, for this item only.
        codes = [t.code for t in topics]
        if len(codes) != len(set(codes)):
            raise ValueError("a topic is listed twice")
        return topics


class ItemTags(Tags):
    """`Tags` with the item's key: one entry of a provider's batch answer."""

    id: str = Field(strict=True)


@dataclass
class Usage:
    """What the provider calls consumed: the eval's cost, the worker's metrics.
    The fake provider reports calls only; its tokens are zero."""

    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, other: Usage) -> None:
        self.calls += other.calls
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens


@dataclass
class BatchResult:
    """The outcome of one batch, item by item: one bad item fails alone, and the
    worker retries only that one."""

    tags: dict[str, Tags] = field(default_factory=dict)
    # Key -> a short reason, for the log and the item's last error.
    errors: dict[str, str] = field(default_factory=dict)
    usage: Usage = field(default_factory=Usage)
    # Set when a provider error that no retry can fix stopped the run (a wrong
    # model id, a missing permission): the worker then backs off instead of
    # burning one delivery of every message in the queue.
    unavailable: str | None = None

    def merge(self, other: BatchResult) -> None:
        self.tags.update(other.tags)
        self.errors.update(other.errors)
        self.usage.add(other.usage)
        self.unavailable = self.unavailable or other.unavailable


def parse_batch(items: Sequence[ItemIn], answer: Sequence[Mapping[str, object]]) -> BatchResult:
    """Check a provider's raw answer (a list of objects) against the items sent.

    Every sent key must come back exactly once with valid tags. A key that is
    missing, repeated or invalid becomes an error for that item; a key that was
    never sent is ignored (a model may invent one; it must not tag anything).
    """
    sent = {item.id for item in items}
    result = BatchResult()
    seen: set[str] = set()
    for entry in answer:
        key = entry.get("id")
        if not isinstance(key, str) or key not in sent:
            continue
        if key in seen:
            result.tags.pop(key, None)
            result.errors[key] = "answered twice"
            continue
        seen.add(key)
        try:
            parsed = ItemTags.model_validate(entry)
        except ValidationError as exc:
            # Only the field names, never the input: the answer may quote the text.
            fields = sorted({".".join(str(p) for p in err["loc"]) for err in exc.errors()})
            result.errors[key] = "invalid: " + ", ".join(fields)
            continue
        result.tags[key] = Tags.model_validate(parsed.model_dump(exclude={"id"}))
    for key in sent - seen:
        result.errors[key] = "missing from the answer"
    return result
