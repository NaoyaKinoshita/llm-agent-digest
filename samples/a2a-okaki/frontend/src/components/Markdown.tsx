import type { ComponentProps } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

/**
 * LLM が書いた文章を表示する。HTML は react-markdown が文字のまま扱う。
 * 画像は出さない（開いただけで外の URL に通信し、URL に入れた会話の中身が漏れうるため）。
 * リンクは別のタブで開く（同じタブで移ると会話が消えるため）。危険な URL は react-markdown が
 * 空にするので、文字だけにする。
 */
export function Markdown({ markdown }: { markdown: string }) {
  return (
    <div className="markdown">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        disallowedElements={["img"]}
        components={{ a: ExternalLink }}
      >
        {markdown}
      </ReactMarkdown>
    </div>
  );
}

function ExternalLink({ href, children }: ComponentProps<"a">) {
  if (!href) return <>{children}</>;
  return (
    <a href={href} title={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  );
}
