import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./Fonts78.css";
import App from "./App.tsx";
import { ThemeProvider } from "./ThemeProvider";
import { loadAppearance } from "./appearance";

void loadAppearance().then((appearance) =>
  createRoot(document.getElementById("root")!).render(
    <StrictMode>
      <ThemeProvider initial={appearance}>
        <App />
      </ThemeProvider>
    </StrictMode>,
  ),
);
