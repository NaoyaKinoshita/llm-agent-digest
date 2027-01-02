import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";

import { Markdown } from "./Markdown";

const render = (markdown: string) =>
  renderToStaticMarkup(<Markdown markdown={markdown} />);

test("リンクは別のタブで開く", () => {
  const html = render("[店](https://example.com/)");
  expect(html).toContain('href="https://example.com/"');
  expect(html).toContain('target="_blank"');
  expect(html).toContain('rel="noopener noreferrer"');
});

test("危険な URL のリンクは文字だけにする", () => {
  const html = render("[押して](javascript:alert(1))");
  expect(html).toContain("押して");
  expect(html).not.toContain("<a");
});

test("画像は出さない", () => {
  expect(render("![x](https://example.com/a.png)")).not.toContain("<img");
});
