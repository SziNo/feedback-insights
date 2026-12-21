import { Link } from "react-router";
import type { FeedbackItem } from "../api/types";
import { CHANNEL_LABELS } from "../api/vocabulary";
import { Badge } from "../ui/Badge";
import { formatDateTime } from "../ui/format";
import { useTopicLabels } from "./queries";
import {
  ReviewedBadge,
  SentimentBadge,
  Stars,
  StatusBadge,
  UrgencyBadge,
} from "./TagBadges";

/** One item of the list. The whole excerpt is the link to the detail. */
export function FeedbackRow({
  item,
  listSearch,
}: {
  item: FeedbackItem;
  listSearch: string;
}) {
  const topicLabel = useTopicLabels();
  return (
    <li className="rounded-lg border border-line bg-surface p-4">
      <div className="mb-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
        <time dateTime={item.receivedAt}>
          {formatDateTime(item.receivedAt)}
        </time>
        <span>{CHANNEL_LABELS[item.channel]}</span>
        {item.product && <span>{item.product}</span>}
        <Stars rating={item.rating} />
        <span className="ml-auto">#{item.id}</span>
      </div>
      <Link
        to={`/feedback/${item.id}`}
        // The list's filters ride along, so "Back to the list" restores them.
        state={{ listSearch }}
        className="block rounded-sm text-sm text-ink hover:text-accent-strong"
      >
        {item.excerpt}
      </Link>
      {item.summary && (
        <p className="mt-1 text-xs text-muted">AI summary: {item.summary}</p>
      )}
      <div className="mt-3 flex flex-wrap items-center gap-1.5">
        {item.status === "done" ? (
          <>
            <SentimentBadge value={item.sentiment} />
            <UrgencyBadge value={item.urgency} />
          </>
        ) : (
          <StatusBadge value={item.status} />
        )}
        {item.topics.map((code) => (
          <Badge key={code}>{topicLabel(code)}</Badge>
        ))}
        {item.humanReviewed && <ReviewedBadge />}
      </div>
    </li>
  );
}
