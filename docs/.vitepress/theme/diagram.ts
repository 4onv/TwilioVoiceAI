/** Opens a copy of the clicked diagram in a full-screen, scrollable dialog. */
export function enableFullScreenDiagrams(): void {
  document.addEventListener("click", (event) => {
    const button = (event.target as Element).closest(".diagram-open");
    const svg = button?.parentElement?.querySelector<SVGSVGElement>(".mermaid svg");
    if (!svg) return;

    const dialog = document.createElement("dialog");
    dialog.className = "diagram-dialog";
    dialog.setAttribute("aria-label", "Diagram");

    const close = document.createElement("button");
    close.type = "button";
    close.textContent = "Close";
    close.onclick = () => dialog.close();

    const canvas = document.createElement("div");
    canvas.className = "diagram-canvas mermaid";
    canvas.tabIndex = 0;
    const copy = svg.cloneNode(true) as SVGSVGElement;
    // Open fitted to the window; the zoom button switches to a readable,
    // scrollable size of at least 1:1.
    const { width, height } = svg.viewBox.baseVal;
    copy.style.maxWidth = "none";
    canvas.append(copy);

    const zoom = document.createElement("button");
    zoom.type = "button";
    let zoomed = false;
    const apply = () => {
      const fit = Math.min(canvas.clientWidth / width, canvas.clientHeight / height);
      const scale = zoomed ? Math.max(1, fit * 2) : fit;
      copy.style.width = `${Math.floor(width * scale)}px`;
      copy.style.height = `${Math.floor(height * scale)}px`;
      canvas.scrollLeft = (canvas.scrollWidth - canvas.clientWidth) / 2;
      zoom.textContent = zoomed ? "Fit" : "Zoom in";
    };
    zoom.onclick = () => {
      zoomed = !zoomed;
      apply();
    };

    const bar = document.createElement("div");
    bar.className = "diagram-bar";
    bar.append(zoom, close);
    dialog.append(bar, canvas);
    dialog.addEventListener("close", () => dialog.remove());
    document.body.append(dialog);
    dialog.showModal();
    apply();
  });
}
