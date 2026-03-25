import type { VerdictLabel } from "@/types";

const VERDICT_CONFIG: Record<VerdictLabel, { label: string; color: string }> = {
  supported: { label: "Supported", color: "#16a34a" },
  partially_supported: { label: "Partial", color: "#d97706" },
  questionable: { label: "Questionable", color: "#ea580c" },
  likely_false: { label: "Likely False", color: "#dc2626" },
  not_fact_checkable: { label: "Not Checkable", color: "#6b7280" },
  outdated: { label: "Outdated", color: "#7c3aed" },
};

interface Props {
  verdict: VerdictLabel | null;
}

export function VerdictBadge({ verdict }: Props) {
  if (!verdict) {
    return (
      <span style={{ background: "#e5e7eb", color: "#6b7280", padding: "2px 8px", borderRadius: 12, fontSize: 12 }}>
        Pending
      </span>
    );
  }
  const { label, color } = VERDICT_CONFIG[verdict] ?? { label: verdict, color: "#6b7280" };
  return (
    <span style={{ background: color, color: "#fff", padding: "2px 8px", borderRadius: 12, fontSize: 12, fontWeight: 600 }}>
      {label}
    </span>
  );
}
