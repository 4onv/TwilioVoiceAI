import DefaultTheme from "vitepress/theme";
import type { Theme } from "vitepress";
import { enableFullScreenDiagrams } from "./diagram";
import "./custom.css";

export default {
  extends: DefaultTheme,
  enhanceApp() {
    if (!import.meta.env.SSR) enableFullScreenDiagrams();
  },
} satisfies Theme;
