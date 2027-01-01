import { A2uiMessageView } from "../a2ui/A2uiMessageView";
import type { ChatMessage } from "../types";

type MessageListProps = { messages: ChatMessage[] };

export function MessageList({ messages }: MessageListProps) {
  return messages.map((message, i) =>
    message.role === "user" ? (
      <div
        key={i}
        className="max-w-[80%] self-end whitespace-pre-wrap rounded-2xl bg-accent-soft px-4 py-3 text-[15px]"
      >
        {message.text}
      </div>
    ) : (
      <div key={i} className="flex flex-col gap-3">
        {message.a2uiMessages.length > 0 && (
          <A2uiMessageView
            messages={message.a2uiMessages}
            datasets={message.datasets}
          />
        )}
        {message.text && (
          <p className="m-0 whitespace-pre-wrap text-[15px] leading-[1.8]">
            {message.text}
          </p>
        )}
      </div>
    ),
  );
}
