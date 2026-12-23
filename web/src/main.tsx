import "@fontsource-variable/bricolage-grotesque";
import "@fontsource-variable/figtree";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./style.css";

if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => null);
createRoot(document.getElementById("root")!).render(<App />);
