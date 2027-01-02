import type { Row } from "./types";

// 画像の余白と題（画面の表示より文字が粗くならないよう、2倍で描く）
const SCALE = 2;
const PADDING = 16;
const TITLE_HEIGHT = 32;
const TITLE_FONT_SIZE = 15;
const LEGEND_FONT_SIZE = 14;
const LEGEND_TEXT_COLOR = "#4a5a51";
const TITLE_COLOR = "#1a2a22";

function loadSvg(svg: SVGSVGElement, width: number, height: number) {
  const clone = svg.cloneNode(true) as SVGSVGElement;
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  clone.setAttribute("width", String(width));
  clone.setAttribute("height", String(height));
  // 画像にすると画面の CSS が届かないので、文字の書体をここで渡す
  clone.style.fontFamily = getComputedStyle(svg).fontFamily;
  const markup = new XMLSerializer().serializeToString(clone);
  return new Promise<HTMLImageElement>((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("chart image load failed"));
    image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(markup)}`;
  });
}

/**
 * 画面のチャートを、題と凡例を付けた PNG にする。
 * recharts の凡例は SVG の外の HTML なので、画面の位置のまま描き足す。
 */
export async function chartImage(
  container: HTMLElement,
  title: string,
): Promise<Blob> {
  const wrapper = container.querySelector<HTMLElement>(".recharts-wrapper");
  const svg = [
    ...(wrapper?.querySelectorAll<SVGSVGElement>("svg.recharts-surface") ?? []),
  ].find((s) => !s.closest(".recharts-legend-wrapper"));
  if (!wrapper || !svg) throw new Error("chart not found");
  const origin = wrapper.getBoundingClientRect();
  const image = await loadSvg(svg, origin.width, origin.height);

  const canvas = document.createElement("canvas");
  canvas.width = (origin.width + PADDING * 2) * SCALE;
  canvas.height = (origin.height + TITLE_HEIGHT + PADDING * 2) * SCALE;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("canvas not available");
  const fontFamily = getComputedStyle(container).fontFamily;
  ctx.scale(SCALE, SCALE);
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, canvas.width / SCALE, canvas.height / SCALE);

  ctx.textBaseline = "middle";
  ctx.fillStyle = TITLE_COLOR;
  ctx.font = `bold ${TITLE_FONT_SIZE}px ${fontFamily}`;
  ctx.fillText(title, PADDING, PADDING + TITLE_HEIGHT / 2, origin.width);

  const top = PADDING + TITLE_HEIGHT;
  ctx.drawImage(image, PADDING, top, origin.width, origin.height);

  ctx.font = `${LEGEND_FONT_SIZE}px ${fontFamily}`;
  for (const item of wrapper.querySelectorAll(".recharts-legend-item")) {
    const icon = item.querySelector<SVGElement>("svg");
    const text = item.querySelector<HTMLElement>(".recharts-legend-item-text");
    if (!icon || !text) continue;
    const color = text.style.color || LEGEND_TEXT_COLOR;
    const iconBox = icon.getBoundingClientRect();
    const textBox = text.getBoundingClientRect();
    const toX = (x: number) => x - origin.left + PADDING;
    const toY = (y: number) => y - origin.top + top;
    ctx.fillStyle = color;
    ctx.fillRect(
      toX(iconBox.left),
      toY(iconBox.top),
      iconBox.width,
      iconBox.height,
    );
    ctx.fillText(
      text.textContent ?? "",
      toX(textBox.left),
      toY(textBox.top + textBox.height / 2),
      origin.width + PADDING - toX(textBox.left),
    );
  }

  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) =>
        blob ? resolve(blob) : reject(new Error("chart image failed")),
      "image/png",
    );
  });
}

/** 表をタブ区切りにする（Excel やスプレッドシートにそのまま貼れる。カンマを入れない元の値のまま） */
export function tableText(columns: string[], rows: Row[]): string {
  const cell = (value: unknown) =>
    String(value ?? "").replace(/[\t\r\n]+/g, " ");
  return [
    columns.map(cell).join("\t"),
    ...rows.map((row) => columns.map((c) => cell(row[c])).join("\t")),
  ].join("\n");
}
