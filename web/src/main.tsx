import "@fontsource-variable/rubik";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { followLinks } from "./navigation";
import { followScreen } from "./screen";
import "./style.css";

if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => null);
followLinks();
followScreen();
createRoot(document.getElementById("root")!).render(<App />);
