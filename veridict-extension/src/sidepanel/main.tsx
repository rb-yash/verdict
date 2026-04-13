import "./styles.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { SidePanel } from "./components/SidePanel";
import { ErrorBoundary } from "./components/ErrorBoundary";

const root = document.getElementById("root");
if (!root) throw new Error("Root element not found");

createRoot(root).render(
  <StrictMode>
    <ErrorBoundary>
      <SidePanel />
    </ErrorBoundary>
  </StrictMode>
);
