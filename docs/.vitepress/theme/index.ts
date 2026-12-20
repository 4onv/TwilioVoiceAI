import DefaultTheme from "vitepress/theme";
import type { Theme } from "vitepress";
import { onMounted } from "vue";
import { enableFullScreenDiagrams } from "./diagram";
import "./custom.css";

export default {
  extends: DefaultTheme,
  setup() {
    onMounted(() => {
      // Keep the decorative shortcut separate from the search button's name.
      document.querySelector(".DocSearch-Button-Keys")?.setAttribute("aria-hidden", "true");
      document.querySelector(".DocSearch-Button")?.setAttribute("aria-keyshortcuts", "Control+k Meta+k");
    });
  },
  enhanceApp() {
    if (!import.meta.env.SSR) enableFullScreenDiagrams();
  },
} satisfies Theme;
