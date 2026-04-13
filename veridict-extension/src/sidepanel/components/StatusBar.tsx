interface Props {
  status: string;
  progress: { extracted: number; verified: number; total: number };
  url: string | null;
}

export function StatusBar({ status, progress, url }: Props) {
  const pct = progress.total > 0 ? Math.round((progress.verified / progress.total) * 100) : 0;
  const isVerifying = status === "verifying";
  const isComplete = status === "complete";

  return (
    <div className="vd-status">
      <div className="vd-status-url">{url ?? "No page"}</div>
      <div className="vd-status-text">
        {status === "extracting" && (
          <>
            <span className="vd-spinner" />
            Extracting claims...
          </>
        )}
        {isVerifying && (
          <>
            <span className="vd-spinner" />
            {progress.verified} of {progress.total} claims verified
          </>
        )}
        {isComplete && (
          <>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--success)" strokeWidth="2.5"><path d="M20 6L9 17l-5-5"/></svg>
            Complete — {progress.total} claims checked
          </>
        )}
        {status === "error" && (
          <>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--danger)" strokeWidth="2.5"><circle cx="12" cy="12" r="10"/><path d="M15 9l-6 6M9 9l6 6"/></svg>
            Error
          </>
        )}
        {status === "idle" && "Ready"}
        {!["extracting", "verifying", "complete", "error", "idle"].includes(status) && status}
      </div>
      {(isVerifying || isComplete) && progress.total > 0 && (
        <div className="vd-progress-bar">
          <div className={`vd-progress-fill ${isVerifying ? "animating" : ""}`} style={{ width: `${pct}%` }} />
        </div>
      )}
    </div>
  );
}
