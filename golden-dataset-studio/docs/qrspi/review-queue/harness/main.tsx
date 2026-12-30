// Screenshot harness for docs/qrspi/review-queue (not part of the app). The real Studio runs against a local root
// built from the public test catalog (tests/minicat.py); ?s=<scene> draws the review inbox proposal over it.
import { createRoot } from "react-dom/client";
import App from "../App";
import { initTheme } from "../shell/theme";
import { setIdentity } from "../shell/reviewer";
import { mount } from "./proposal";

const s = new URLSearchParams(location.search).get("s") ?? "base";
try { localStorage.setItem("studio.tour.seen", "1"); } catch { /* */ }
setIdentity("SME A", "sme");
initTheme();
createRoot(document.getElementById("root")!).render(<App />);
if (s !== "base") setTimeout(() => mount(s), 2500);
