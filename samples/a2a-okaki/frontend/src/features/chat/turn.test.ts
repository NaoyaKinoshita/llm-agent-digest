import { expect, test } from "vitest";

import { applyEvent, createTurn } from "./turn";
import type { ArtifactPart, ChatEvent } from "./types";

const part = (artifactId: string, data: unknown): ArtifactPart => ({
  artifact_id: artifactId,
  artifact_name: "dashboard",
  agent: "okaki_analytics",
  media_type: "application/a2ui+json",
  data,
});

const apply = (...events: ChatEvent[]) =>
  events.reduce(applyEvent, createTurn("質問"));

test("同じ artifact_id のパートは、届いた順に1つの画面へまとめる", () => {
  const turn = apply(
    { name: "part", data: part("a", 1) },
    { name: "part", data: part("b", 2) },
    { name: "part", data: part("a", 3) },
  );
  const grouped = turn.artifacts.map((a) => [a.id, a.parts.map((p) => p.data)]);
  expect(grouped).toEqual([
    ["a", [1, 3]],
    ["b", [2]],
  ]);
  expect(turn.artifacts[0].agent).toBe("okaki_analytics");
});

test("done が届くまでは待ち状態のまま", () => {
  const text: ChatEvent = { name: "text", data: { text: "答え" } };
  expect(apply(text).status).toBe("waiting");
  expect(apply(text, { name: "done", data: {} })).toMatchObject({
    status: "done",
    texts: ["答え"],
  });
});

test("失敗しても、届いた画面は残す", () => {
  const turn = apply(
    { name: "part", data: part("a", 1) },
    { name: "error", data: { message: "失敗" } },
  );
  expect(turn).toMatchObject({ status: "failed", errorMessage: "失敗" });
  expect(turn.artifacts).toHaveLength(1);
});
