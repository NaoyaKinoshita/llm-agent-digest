import type { ProcessableMessage } from "@a2ui/web_core";

export type ChatPhase = "reading" | "fetching" | "charting";

export type ChartType = "bar" | "pie" | "radar" | "table";

export type Row = Record<string, unknown>;

export type Dataset = {
  columns: string[];
  rows: Row[];
  truncated: boolean;
};

/** POST /api/chat の SSE イベント（backend/app/service.py と揃える） */
export type ChatEvent =
  | { event: "phase"; data: { phase: ChatPhase } }
  | { event: "a2ui"; data: { messages: ProcessableMessage[] } }
  | { event: "dataset"; data: Dataset & { result_id: string } }
  | { event: "text"; data: { text: string } }
  | { event: "error"; data: { message: string } }
  | { event: "done"; data: { session_id: string } };

export type UserMessage = { role: "user"; text: string };

export type AssistantMessage = {
  role: "assistant";
  text: string;
  a2uiMessages: ProcessableMessage[];
  datasets: Record<string, Dataset>;
};

export type ChatMessage = UserMessage | AssistantMessage;
