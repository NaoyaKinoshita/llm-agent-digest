import "./index.css";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { ChatPage } from "@/features/chat/pages/ChatPage";

const root = document.getElementById("root");
if (!root) {
  throw new Error("index.html に #root が必要です");
}

createRoot(root).render(
  <StrictMode>
    <ChatPage />
  </StrictMode>,
);
