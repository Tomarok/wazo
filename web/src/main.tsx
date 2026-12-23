import "@fontsource-variable/rubik";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { followLinks } from "./navigation";
import "./style.css";

if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => null);
followLinks();
createRoot(document.getElementById("root")!).render(<App />);
