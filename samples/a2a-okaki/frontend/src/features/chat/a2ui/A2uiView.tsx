import "./styles.css";

import {
  A2uiSurface,
  MarkdownComponentContext,
  type ReactCatalogComponent,
} from "@a2ui/react";
import {
  MessageProcessor,
  type ProcessableMessage,
  type SurfaceModel,
} from "@a2ui/web_core";
import { useEffect, useState } from "react";

import { Markdown } from "@/components/Markdown";

import type { Artifact } from "../types";
import { analyticsCatalog } from "./catalog";

type ViewState =
  | { status: "building" }
  | { status: "failed" }
  | { status: "ready"; surfaces: SurfaceModel<ReactCatalogComponent>[] };

// root から順に描くので、無いと何も出ず、エラーにもならない
const hasRoot = (surface: SurfaceModel<ReactCatalogComponent>) =>
  surface.componentsModel.get("root") !== undefined;

/**
 * A2UI の画面1つ（artifact 1つ分のメッセージ列）を描く。
 * 別の artifact と surfaceId が重なっても混ざらないよう、processor は artifact ごとに分ける。
 */
export function A2uiView({ artifact }: { artifact: Artifact }) {
  const [view, setView] = useState<ViewState>({ status: "building" });

  useEffect(() => {
    const processor = new MessageProcessor<ReactCatalogComponent>([
      analyticsCatalog,
    ]);
    try {
      processor.processMessages(
        artifact.parts.map((part) => part.data as ProcessableMessage),
      );
      const surfaces = [...processor.model.surfacesMap.values()];
      setView(
        surfaces.length > 0 && surfaces.every(hasRoot)
          ? { status: "ready", surfaces }
          : { status: "failed" },
      );
    } catch (error) {
      console.error("a2ui messages rejected", error);
      setView({ status: "failed" });
    }
    return () => processor.dispose();
  }, [artifact]);

  if (view.status === "building") return null;
  if (view.status === "failed") return <A2uiError />;
  return (
    <MarkdownComponentContext.Provider value={Markdown}>
      <div className="chat-a2ui-surface flex flex-col gap-4">
        {view.surfaces.map((surface) => (
          <A2uiSurface key={surface.id} surface={surface} />
        ))}
      </div>
    </MarkdownComponentContext.Provider>
  );
}

export function A2uiError() {
  return (
    <p className="text-sm text-alert">
      画面の組み立てに失敗しました。もう一度お試しください。
    </p>
  );
}
