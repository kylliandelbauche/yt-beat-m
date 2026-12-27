import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./Fonts78.css";
import App from "./App.tsx";
import { ThemeProvider } from "./ThemeProvider";
import { loadAppearance } from "./appearance";

// The engine serves these fonts locally, but a first launch can be slow. Render once they
// are ready, so no weight keeps the system font; never wait more than two seconds.
const fonts = Promise.race([
  Promise.allSettled(Array.from(document.fonts, (face) => face.load())),
  new Promise((resolve) => setTimeout(resolve, 2000)),
]);

void Promise.all([loadAppearance(), fonts]).then(([appearance]) =>
  createRoot(document.getElementById("root")!).render(
    <StrictMode>
      <ThemeProvider initial={appearance}>
        <App />
      </ThemeProvider>
    </StrictMode>,
  ),
);
