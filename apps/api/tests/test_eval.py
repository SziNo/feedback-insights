"""The eval: metrics on small hand-made cases, and the command on the real sample."""

import json
from pathlib import Path

import pytest

from feedback_insights import cli
from feedback_insights.ai import eval as ai_eval
from feedback_insights.ai.schema import BatchResult, Tags, TopicTag
from feedback_insights.vocabulary import Channel, Sentiment, TopicCode, Urgency

SAMPLE = Path(__file__).parent.parent / "sample-data"
T = TopicCode


def truth(*topics: TopicCode, sentiment: str = "negative", urgency: str = "low") -> ai_eval.Truth:
    return ai_eval.Truth(
        topics=frozenset(topics),
        sentiment=Sentiment(sentiment),
        urgency=Urgency(urgency),
        kind="normal",
    )


def tags(*topics: TopicCode, sentiment: str = "negative", urgency: str = "low") -> Tags:
    return Tags(
        sentiment=Sentiment(sentiment),
        sentiment_score=0.0,
        urgency=Urgency(urgency),
        topics=[TopicTag(code=t, confidence=0.9) for t in topics],
        summary="x",
    )


def test_score_counts_topics_sentiment_urgency_and_errors() -> None:
    want = {
        "a": truth(T.DELIVERY, T.PRICE),
        "b": truth(T.DELIVERY, sentiment="positive"),
        "c": truth(T.BATTERY, urgency="high"),
        "d": truth(T.RETURNS),
    }
    got = BatchResult(
        tags={
            "a": tags(T.DELIVERY),  # price missed
            "b": tags(T.DELIVERY, T.QUALITY, sentiment="positive"),  # quality extra
            "c": tags(T.BATTERY, sentiment="neutral"),  # urgency and sentiment wrong
        },
        errors={"d": "missing from the answer"},
    )

    report = ai_eval.score(want, want, got)

    assert report["items"] == 4
    assert report["errors"] == 1
    delivery = report["topics"]["perTopic"]["delivery"]
    assert delivery == {"precision": 1.0, "recall": 1.0, "f1": 1.0, "support": 2}
    assert report["topics"]["perTopic"]["price"]["recall"] == 0.0
    assert report["topics"]["perTopic"]["quality"]["precision"] == 0.0
    # The failed item counts in no metric: returns has no support among tagged items.
    assert report["topics"]["perTopic"]["returns"]["support"] == 0
    assert report["topics"]["perTopic"]["warranty"]["f1"] is None
    micro = report["topics"]["micro"]  # tp 3, fp 1, fn 1
    assert (micro["precision"], micro["recall"], micro["f1"]) == (0.75, 0.75, 0.75)
    assert report["sentiment"]["accuracy"] == round(2 / 3, 3)
    assert report["sentiment"]["confusion"]["negative"] == {"negative": 1, "neutral": 1}
    assert report["urgency"]["accuracy"] == round(2 / 3, 3)


def test_score_with_nothing_tagged_is_none_not_zero() -> None:
    report = ai_eval.score(["a"], {"a": truth(T.PRICE)}, BatchResult(errors={"a": "x"}))
    assert report["sentiment"]["accuracy"] is None
    assert report["topics"]["macroF1"] is None


def test_choose_is_reproducible_and_keeps_file_order() -> None:
    items, _ = ai_eval.load_sample(SAMPLE)
    first = ai_eval.choose(items, 50, seed=7)
    assert first == ai_eval.choose(items, 50, seed=7)
    assert first != ai_eval.choose(items, 50, seed=8)
    assert [i.id for i in first] == sorted(i.id for i in first)
    assert ai_eval.choose(items, None, seed=7) == items


def test_load_sample_reads_both_files() -> None:
    items, want = ai_eval.load_sample(SAMPLE)
    assert len(items) == len(want) == 4000
    assert items[0].channel in set(Channel)
    assert {t.kind for t in want.values()} == {"normal", "mismatch", "injection", "pii"}
    assert any(len(t.topics) == 2 for t in want.values())


def test_load_sample_refuses_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ai_eval.EvalDataError, match="cannot read"):
        ai_eval.load_sample(tmp_path)


def test_eval_command_on_a_sample(capsys: pytest.CaptureFixture[str]) -> None:
    cli.main(["eval", "--data-dir", str(SAMPLE), "--sample", "300", "--seed", "3"])

    report = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert report["items"] == 300
    assert report["errors"] == 0
    assert report["masked"] is True
    assert report["provider"] == {"modelId": "fake", "promptVersion": "fake-1"}
    assert set(report["byKind"]) <= {"normal", "mismatch", "injection", "pii"}
    # The fake provider shares the generator's vocabulary: high, but not a benchmark.
    assert report["topics"]["micro"]["f1"] > 0.9


def test_eval_command_needs_no_database_settings(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # clean_env removed every DB_* variable; the eval must still run.
    monkeypatch.setenv("MASK_PII", "false")
    cli.main(["eval", "--data-dir", str(SAMPLE), "--sample", "10"])
    out = capsys.readouterr().out
    assert "masking is off" in out
    assert json.loads(out.strip().splitlines()[-1])["masked"] is False


def test_eval_command_bad_data_dir_exits_1(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["eval", "--data-dir", str(tmp_path)])
    assert excinfo.value.code == 1


def test_eval_command_refuses_a_zero_sample() -> None:
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["eval", "--sample", "0"])
    assert excinfo.value.code == 2
