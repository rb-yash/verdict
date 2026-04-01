import type { VerdictLabel } from "@/types";

const VERDICT_CONFIG: Record<string, { label: string; icon: string }> = {
  supported: { label: "Supported", icon: "\u2713" },
  partially_supported: { label: "Partial", icon: "~" },
  questionable: { label: "Questionable", icon: "?" },
  likely_false: { label: "Likely False", icon: "\u2717" },
  not_fact_checkable: { label: "Not Checkable", icon: "\u2014" },
  outdated: { label: "Outdated", icon: "\u23F1" },
};

interface Props {
  verdict: VerdictLabel | null;
}

export function VerdictBadge({ verdict }: Props) {
  if (!verdict) {
    return <span className="vd-badge pending">Pending</span>;
  }
  const config = VERDICT_CONFIG[verdict] ?? { label: verdict, icon: "?" };
  return (
    <span className={`vd-badge ${verdict}`}>
      {config.icon} {config.label}
    </span>
  );
}
