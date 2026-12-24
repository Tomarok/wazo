/**
 * Real size of the page, given to the style sheet as `--page` and `--height`.
 *
 * An app installed on an iPhone is wrongly measured by iOS in two ways:
 * - on iPhone Duo, 100vw may count the strip of the clock, hence the width of the page itself;
 * - opened upright, 100dvh may be short by exactly one status bar until the phone is turned,
 *   which left a band under every screen.
 */
export function followScreen() {
  const root = document.documentElement;
  new ResizeObserver(([entry]) => root.style.setProperty("--page", `${entry.contentRect.width}px`)).observe(document.body);

  if (!("standalone" in navigator && navigator.standalone)) return;
  const probe = document.createElement("div");
  probe.className = "probe";
  document.body.append(probe);
  const measure = () => {
    const { height, paddingTop, paddingBottom } = getComputedStyle(probe);
    const upright = innerHeight > innerWidth;
    // iOS does not swap the two sides of the screen when the phone is turned.
    const full = upright ? Math.max(screen.width, screen.height) : Math.min(screen.width, screen.height);
    const missing = full - parseFloat(height);
    // Any other difference is a real one, such as a bar of the system: it is left alone.
    const short = [paddingTop, paddingBottom].some((bar) => parseFloat(bar) > 0 && Math.abs(missing - parseFloat(bar)) < 2);
    root.classList.toggle("short", short);
    if (short) root.style.setProperty("--height", `${full}px`);
    else root.style.removeProperty("--height");
  };
  new ResizeObserver(measure).observe(probe);
  window.addEventListener("resize", measure);
  window.addEventListener("pageshow", measure);
}
