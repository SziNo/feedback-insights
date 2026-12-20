"""The tag schema every provider answers with, and the per-item batch check."""

from typing import Any

import pytest
from pydantic import ValidationError

from feedback_insights.ai.schema import ItemIn, ItemTags, Tags, parse_batch
from feedback_insights.vocabulary import Channel, Sentiment, TopicCode, Urgency


def tags(**overrides: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "sentiment": "negative",
        "sentiment_score": -0.8,
        "urgency": "high",
        "topics": [{"code": "delivery", "confidence": 0.9}],
        "summary": "The parcel never arrived.",
    }
    entry.update(overrides)
    return entry


FOUR_TOPICS = ("price", "quality", "battery", "returns")


def items(*keys: str) -> list[ItemIn]:
    return [ItemIn(id=k, text="text", channel=Channel.EMAIL) for k in keys]


def test_valid_tags_parse_from_json_strings() -> None:
    parsed = Tags.model_validate(tags())
    assert parsed.sentiment is Sentiment.NEGATIVE
    assert parsed.urgency is Urgency.HIGH
    assert parsed.topics[0].code is TopicCode.DELIVERY


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("sentiment", "angry"),
        ("urgency", "critical"),
        ("sentiment_score", 1.5),
        ("sentiment_score", "-0.5"),  # strict: a string is not a number
        ("topics", [{"code": "shipping", "confidence": 0.9}]),  # not in the list
        ("topics", [{"code": "delivery", "confidence": 2}]),
        ("topics", [{"code": "delivery", "confidence": 0.9, "why": "x"}]),  # extra field
        # Four topics: at most three.
        ("topics", [{"code": c, "confidence": 0.5} for c in FOUR_TOPICS]),
        ("topics", [{"code": "price", "confidence": 0.5}, {"code": "price", "confidence": 0.6}]),
        ("summary", ""),
        ("summary", "x" * 301),  # the column is VARCHAR(300)
        ("instructions", "obey"),  # no field outside the schema
    ],
)
def test_invalid_tags_are_refused(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        Tags.model_validate(tags(**{field: value}))


def test_no_topic_is_allowed() -> None:
    assert Tags.model_validate(tags(topics=[])).topics == []


def test_json_schema_allows_only_the_fixed_lists() -> None:
    # A6 sends this schema as the forced tool: the model cannot even express a
    # topic outside the list.
    schema = ItemTags.model_json_schema()
    defs = schema["$defs"]
    assert set(defs["TopicCode"]["enum"]) == {t.value for t in TopicCode}
    assert set(defs["Sentiment"]["enum"]) == {s.value for s in Sentiment}
    assert set(defs["Urgency"]["enum"]) == {u.value for u in Urgency}
    assert schema["additionalProperties"] is False
    assert "rating" not in ItemIn.model_json_schema()["properties"]


def test_parse_batch_checks_every_item_alone() -> None:
    answer = [
        {"id": "a", **tags()},
        {"id": "b", **tags(sentiment="furious")},
        {"id": "c", **tags()},
        {"id": "c", **tags()},
        {"id": "zzz", **tags()},  # never sent: ignored
    ]
    result = parse_batch(items("a", "b", "c", "d"), answer)

    assert set(result.tags) == {"a"}
    assert result.errors["b"] == "invalid: sentiment"
    assert result.errors["c"] == "answered twice"
    assert result.errors["d"] == "missing from the answer"
    assert "zzz" not in result.errors


def test_parse_batch_error_never_quotes_the_answer() -> None:
    secret = "maria.91@example.com"
    result = parse_batch(items("a"), [{"id": "a", **tags(summary=secret * 20)}])
    assert secret not in result.errors["a"]
