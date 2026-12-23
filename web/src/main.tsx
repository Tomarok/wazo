import "@fontsource-variable/rubik";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./style.css";

if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => null);
// An open app may ask for a screen of the previous version after an update.
window.addEventListener("vite:preloadError", () => location.reload());
createRoot(document.getElementById("root")!).render(<App />);
