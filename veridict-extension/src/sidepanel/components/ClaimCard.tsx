import { useState } from "react";
import type { Claim, ClaimVerificationResult } from "@/types";
import { VerdictBadge } from "./VerdictBadge";

interface Props {
  claim: Claim;
  verification: ClaimVerificationResult | undefined;
  index: number;
}

export function ClaimCard({ claim, verification, index }: Props) {
  const [evidenceOpen, setEvidenceOpen] = useState(false);
  const verdictClass = verification?.verdict ?? "pending";

  return (
    <div className={`vd-claim ${verdictClass}`}>
      <div className="vd-claim-header">
        <span className="vd-claim-number">{index + 1}</span>
        <div className="vd-claim-text">{claim.text}</div>
        <VerdictBadge verdict={verification?.verdict ?? null} />
      </div>

      {verification?.explanation && (
        <div className="vd-claim-explanation">{verification.explanation}</div>
      )}

      {verification?.evidence && verification.evidence.length > 0 && (
        <>
          <button
            className={`vd-claim-evidence-toggle ${evidenceOpen ? "open" : ""}`}
            onClick={() => setEvidenceOpen(!evidenceOpen)}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M9 18l6-6-6-6"/></svg>
            {verification.evidence.length} source{verification.evidence.length !== 1 ? "s" : ""}
          </button>
          {evidenceOpen && (
            <ul className="vd-evidence-list">
              {verification.evidence.map((e) => (
                <li key={e.id} className="vd-evidence-item">
                  <span className="vd-evidence-dot" />
                  <div>
                    {e.url.startsWith("http") ? (
                      <a href={e.url} target="_blank" rel="noopener noreferrer" className="vd-evidence-link">
                        {e.siteName || new URL(e.url).hostname}
                      </a>
                    ) : (
                      <span className="vd-evidence-link">{e.siteName || e.url}</span>
                    )}
                    {e.snippet && <div className="vd-evidence-snippet">{e.snippet.slice(0, 120)}...</div>}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
