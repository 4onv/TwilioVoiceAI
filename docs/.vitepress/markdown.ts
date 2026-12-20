import type MarkdownIt from "markdown-it";

// Sections that describe the planned system rather than the running prototype.
const TARGET = /^(architecture|components|concept|cost|feedback|robustness)\//;
const NOTICE = [
  "",
  "::: warning Target design",
  "This page describes the planned system, not all of which is built. See [what runs today](/api/#built-today-vs-target).",
  ":::",
];
const CONTAINERS: Record<string, string> = { newhere: "tip", question: "info", warning: "warning" };

/**
 * The handbook uses MkDocs syntax. Translate it to VitePress's own:
 *   !!! type "Title" + indented body  ->  ::: container Title
 *   === "Label" + indented body       ->  ::: info Label
 *   - [ ] item                        ->  a checkbox
 */
export function translate(source: string, page = ""): string {
  const out: string[] = [];
  const lines = source.split("\n");
  let fence = "";
  let notice = TARGET.test(page);
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const mark = /^\s*(`{3,}|~{3,})/.exec(line)?.[1];
    if (mark && !fence) fence = mark;
    else if (mark && line.trim() === fence) fence = "";
    const block = !fence && /^(?:!!! ([\w-]+)|===)(?: "(.*)")?\s*$/.exec(line);
    if (!block) {
      out.push(fence ? line : line.replace(/^(\s*[-*] )\[([ xX])\] /, (_, bullet, state) =>
        `${bullet}<input type="checkbox" disabled${state === " " ? "" : " checked"}> `));
      if (notice && line.startsWith("# ")) {
        out.push(...NOTICE);
        notice = false;
      }
      continue;
    }
    const body: string[] = [];
    while (i + 1 < lines.length && /^(\s*$| {4})/.test(lines[i + 1])) body.push(lines[++i].slice(4));
    const type = block[1] ? (CONTAINERS[block[1]] ?? "info") : "info";
    out.push(`::: ${type} ${block[2] ?? ""}`, ...translate(body.join("\n")).split("\n"), ":::", "");
  }
  return out.join("\n");
}

/** VitePress's default slugs without the "_" before digits, to match GitHub (#3-metrics). */
export function slugify(text: string): string {
  return text
    .normalize("NFKD")
    .replace(/[\u0300-\u036F]/g, "")
    .replace(/[\s~`!@#$%^&*()\-_+=[\]{}|\\;:"'“”‘’<>,.?/]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .toLowerCase();
}

export function handbook(md: MarkdownIt): void {
  md.core.ruler.after("normalize", "handbook_syntax", (state) => {
    state.src = translate(state.src, state.env?.relativePath);
  });

  // Full-screen button on diagrams; theme/diagram.ts handles the click.
  const fence = md.renderer.rules.fence!;
  md.renderer.rules.fence = (tokens, idx, ...rest) => {
    const html = fence(tokens, idx, ...rest);
    return tokens[idx].info.trim() === "mermaid"
      ? `<div class="diagram"><button type="button" class="diagram-open" aria-label="Open diagram full screen" title="Full screen">⛶</button>${html}</div>\n`
      : html;
  };
}
