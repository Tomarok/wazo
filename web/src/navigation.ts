/**
 * Opens a screen without a browser navigation: an installed iPhone app was seen
 * reloading completely each time the part of the address after "#" changed.
 */
export function go(screen: string, replace = false) {
  history[replace ? "replaceState" : "pushState"](null, "", `#${screen}`);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

/** Makes every link to a screen use `go`. */
export function followLinks() {
  document.addEventListener("click", (event) => {
    if (event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey) return;
    const link = (event.target as Element).closest('a[href^="#"]');
    if (!link) return;
    event.preventDefault();
    go(link.getAttribute("href")!.slice(1));
  });
}

/** Where two panes stand side by side, as in the style sheet. */
export const wideScreen = matchMedia("(min-width: 700px)");
export const watchWidth = (changed: () => void) => {
  wideScreen.addEventListener("change", changed);
  return () => wideScreen.removeEventListener("change", changed);
};
