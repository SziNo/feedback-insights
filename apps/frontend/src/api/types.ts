/**
 * Short names for the API's shapes. They all come from schema.ts, which is
 * generated from the backend's OpenAPI document (npm run gen:api): nothing here
 * is written by hand, so the frontend cannot drift from the real API.
 */
import type { components } from "./schema";

type Schemas = components["schemas"];

export type Channel = Schemas["Channel"];
export type Sentiment = Schemas["Sentiment"];
export type Urgency = Schemas["Urgency"];
export type Status = Schemas["Status"];
export type TopicCode = Schemas["TopicCode"];
export type SortKey = Schemas["SortKey"];
export type Role = Schemas["Role"];

export type SessionOut = Schemas["SessionOut"];
export type User = Schemas["UserOut"];
export type FeedbackItem = Schemas["FeedbackItemOut"];
export type FeedbackPage = Schemas["FeedbackPage"];
export type FeedbackDetail = Schemas["FeedbackDetailOut"];
export type FeedbackTopic = Schemas["FeedbackTopicOut"];
export type Topic = Schemas["TopicOut"];
export type Correction = Schemas["CorrectionOut"];
export type TagsIn = Schemas["TagsIn"];
