import { Component, ReactNode } from "react";

interface Props { children: ReactNode; }
interface State { hasError: boolean; error: string; }

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, error: "" };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error: error.message };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="vd-empty">
          <div className="vd-empty-icon" style={{ background: "var(--danger-light)" }}>
            <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="var(--danger)" strokeWidth="1.5">
              <circle cx="12" cy="12" r="10"/><path d="M15 9l-6 6M9 9l6 6"/>
            </svg>
          </div>
          <div className="vd-empty-title">Something went wrong</div>
          <div className="vd-empty-desc">{this.state.error}</div>
          <button className="vd-btn vd-btn-primary" onClick={() => this.setState({ hasError: false, error: "" })}>
            Try again
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
