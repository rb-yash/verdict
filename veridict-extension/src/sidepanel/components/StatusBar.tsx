interface Props {
  status: string;
  progress: { extracted: number; verified: number; total: number };
  url: string | null;
}

export function StatusBar({ status, progress, url }: Props) {
  const pct = progress.total > 0 ? Math.round((progress.verified / progress.total) * 100) : 0;

  const STATUS_LABELS: Record<string, string> = {
    idle: "Ready",
    extracting: "Extracting claims…",
    verifying: `Verifying ${progress.verified}/${progress.total} claims`,
    complete: "Complete",
    error: "Error",
  };

  return (
    <div style={{ padding: "8px 12px", borderBottom: "1px solid #e5e7eb", fontSize: 12 }}>
      <div style={{ color: "#6b7280", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
        {url ?? "No page"}
      </div>
      <div style={{ marginTop: 4, color: "#374151", fontWeight: 500 }}>
        {STATUS_LABELS[status] ?? status}
      </div>
      {(status === "verifying" || status === "complete") && progress.total > 0 && (
        <div style={{ marginTop: 4, height: 4, background: "#e5e7eb", borderRadius: 2 }}>
          <div style={{ width: `${pct}%`, height: "100%", background: "#2563eb", borderRadius: 2, transition: "width 0.3s" }} />
        </div>
      )}
    </div>
  );
}
