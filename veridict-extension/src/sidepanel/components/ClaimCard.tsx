import { useState } from "react";
import type { Claim, ClaimVerificationResult } from "@/types";
import { VerdictBadge } from "./VerdictBadge";

interface Props {
  claim: Claim;
  verification: ClaimVerificationResult | undefined;
}

export function ClaimCard({ claim, verification }: Props) {
  const [evidenceOpen, setEvidenceOpen] = useState(false);

  return (
    <div style={{ border: "1px solid #e5e7eb", borderRadius: 8, padding: 12, marginBottom: 8 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
        <p style={{ margin: 0, fontSize: 14, flex: 1 }}>{claim.text}</p>
        <VerdictBadge verdict={verification?.verdict ?? null} />
      </div>

      {verification?.explanation && (
        <p style={{ marginTop: 8, fontSize: 13, color: "#6b7280" }}>{verification.explanation}</p>
      )}

      {verification?.evidence && verification.evidence.length > 0 && (
        <div style={{ marginTop: 8 }}>
          <button
            onClick={() => setEvidenceOpen(!evidenceOpen)}
            style={{ fontSize: 12, color: "#2563eb", background: "none", border: "none", cursor: "pointer", padding: 0 }}
          >
            {evidenceOpen ? "Hide" : "Show"} {verification.evidence.length} source{verification.evidence.length !== 1 ? "s" : ""}
          </button>
          {evidenceOpen && (
            <ul style={{ marginTop: 4, paddingLeft: 16, fontSize: 12, color: "#374151" }}>
              {verification.evidence.map((e) => (
                <li key={e.id} style={{ marginBottom: 4 }}>
                  {e.url.startsWith("http") ? (
                    <a href={e.url} target="_blank" rel="noopener noreferrer">{e.siteName || e.url}</a>
                  ) : (
                    <span>{e.siteName || e.url}</span>
                  )}
                  {e.snippet && <span> — {e.snippet.slice(0, 120)}…</span>}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
