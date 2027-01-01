import "./styles.css";

import { A2uiSurface, type ReactCatalogComponent } from "@a2ui/react";
import {
  MessageProcessor,
  type ProcessableMessage,
  type SurfaceModel,
} from "@a2ui/web_core";
import { useEffect, useState } from "react";

import { analyticsCatalog } from "./catalog";

type A2uiMessageViewProps = { messages: ProcessableMessage[] };

/**
 * サーバーから届いた A2UI v1.0 メッセージ（createSurface / updateComponents / updateDataModel）を
 * MessageProcessor に流し込んで描画する。
 */
export function A2uiMessageView({ messages }: A2uiMessageViewProps) {
  const [surfaces, setSurfaces] = useState<
    SurfaceModel<ReactCatalogComponent>[]
  >([]);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const processor = new MessageProcessor<ReactCatalogComponent>([
      analyticsCatalog,
    ]);
    try {
      processor.processMessages(messages);
      setSurfaces([...processor.model.surfacesMap.values()]);
      setFailed(false);
    } catch (e: unknown) {
      console.warn("A2UI surface render failed:", e);
      setFailed(true);
    }
    return () => processor.dispose();
  }, [messages]);

  if (failed) {
    return (
      <p className="m-0 text-sm text-alert">画面の組み立てに失敗しました。</p>
    );
  }

  return (
    <div className="composer-a2ui-surface flex flex-col gap-4">
      {surfaces.map((surface) => (
        <A2uiSurface key={surface.id} surface={surface} />
      ))}
    </div>
  );
}
