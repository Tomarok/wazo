import "@fontsource-variable/rubik";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { followLinks } from "./navigation";
import "./style.css";

if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => null);
followLinks();
// An installed app on iPhone Duo may count the strip of the clock in 100vw and in the window:
// the screens that cover everything follow the page itself, which is always right.
new ResizeObserver(([entry]) => {
  document.documentElement.style.setProperty("--page", `${entry.contentRect.width}px`);
}).observe(document.body);
createRoot(document.getElementById("root")!).render(<App />);
