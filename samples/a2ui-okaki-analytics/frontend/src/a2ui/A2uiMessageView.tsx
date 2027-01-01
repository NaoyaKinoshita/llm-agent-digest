import "./styles.css";

import { A2uiSurface, type ReactCatalogComponent } from "@a2ui/react";
import {
  MessageProcessor,
  type ProcessableMessage,
  type SurfaceModel,
} from "@a2ui/web_core";
import { useEffect, useState } from "react";

import type { Dataset } from "../types";
import { analyticsCatalog } from "./catalog";
import { A2UI_DATASET_PATH_PREFIX, A2UI_PROTOCOL_VERSION } from "./const";

type A2uiMessageViewProps = {
  messages: ProcessableMessage[];
  datasets: Record<string, Dataset>;
};

/**
 * SSE で届いた A2UI v1.0 メッセージと dataset を MessageProcessor に流し込んで描画する。
 * 1) createSurface / updateComponents を処理してレイアウトを生成
 * 2) updateDataModel で実データを /datasets/<result_id> へ注入
 */
export function A2uiMessageView({ messages, datasets }: A2uiMessageViewProps) {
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
      const created = [...processor.model.surfacesMap.values()];
      processor.processMessages(
        created.flatMap((surface) =>
          Object.entries(datasets).map(([resultId, value]) => ({
            version: A2UI_PROTOCOL_VERSION,
            updateDataModel: {
              surfaceId: surface.id,
              path: `${A2UI_DATASET_PATH_PREFIX}${resultId}`,
              value,
            },
          })),
        ),
      );
      setSurfaces(created);
      setFailed(false);
    } catch (e: unknown) {
      console.warn("A2UI surface render failed:", e);
      setFailed(true);
    }
    return () => processor.dispose();
  }, [messages, datasets]);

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
