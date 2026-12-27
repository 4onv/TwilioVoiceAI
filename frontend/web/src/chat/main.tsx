import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { ChatPage } from "./ChatPage";
import "../styles/index.css";
import "./chat.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode><ChatPage /></StrictMode>,
);
