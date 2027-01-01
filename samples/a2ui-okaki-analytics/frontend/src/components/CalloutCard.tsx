export type CalloutTone = "insight" | "tip" | "caution";

const TONE_STYLES: Record<
  CalloutTone,
  { wrapper: string; iconBox: string; title: string; icon: string }
> = {
  insight: {
    wrapper: "border-[#d8e6dd] border-l-[#1f6b4f] bg-[#f3f8f5]",
    iconBox: "bg-[#e2ede6] text-[#154a37]",
    title: "text-[#154a37]",
    icon: "M12 3a6 6 0 00-3.5 10.9V17h7v-3.1A6 6 0 0012 3zM9 21h6M10 17v2m4-2v2",
  },
  tip: {
    wrapper: "border-[#d6e4ff] border-l-[#2563eb] bg-[#f4f8ff]",
    iconBox: "bg-[#dbeafe] text-[#1e40af]",
    title: "text-[#1e40af]",
    icon: "M12 22a10 10 0 100-20 10 10 0 000 20zm0-11v5m0-8h.01",
  },
  caution: {
    wrapper: "border-[#f6d9c5] border-l-[#c2410c] bg-[#fff7f0]",
    iconBox: "bg-[#ffedd5] text-[#9a3412]",
    title: "text-[#9a3412]",
    icon: "M12 9v4m0 4h.01M10.3 3.9L1.8 18a2 2 0 001.7 3h17a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z",
  },
};

export type CalloutCardProps = {
  title: string;
  body: string;
  tone: CalloutTone;
};

/** A2UI インサイト・要点カード。左アクセント枠とアイコンで結論を強調する。 */
export function CalloutCard({ title, body, tone }: CalloutCardProps) {
  const styles = TONE_STYLES[tone];
  return (
    <aside
      className={`flex items-start gap-3 rounded-xl border border-l-4 px-4 py-3.5 ${styles.wrapper}`}
    >
      <span
        aria-hidden="true"
        className={`mt-0.5 inline-flex size-7 shrink-0 items-center justify-center rounded-lg ${styles.iconBox}`}
      >
        <svg
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d={styles.icon} />
        </svg>
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <p className={`m-0 text-sm font-bold ${styles.title}`}>{title}</p>
        <p className="m-0 whitespace-pre-wrap text-[14px] leading-[1.75] text-ink">
          {body}
        </p>
      </div>
    </aside>
  );
}
