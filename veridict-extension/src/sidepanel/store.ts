import { create } from "zustand";
import type { Claim, ClaimVerificationResult, PageAnalysisResponse, AnalysisSummary } from "@/types";

type AnalysisStatus = "idle" | "extracting" | "verifying" | "complete" | "error";

interface AnalysisStore {
  // State
  enabled: boolean;
  status: AnalysisStatus;
  currentUrl: string | null;
  contentHash: string | null;
  language: string | null;
  analysis: PageAnalysisResponse | null;
  claims: Claim[];
  verifications: Map<string, ClaimVerificationResult>;
  summary: AnalysisSummary | null;
  progress: { extracted: number; verified: number; total: number };
  error: string | null;

  // Actions
  setEnabled: (enabled: boolean) => void;
  startAnalysis: (url: string, contentHash: string, language: string) => void;
  handleSSEEvent: (eventType: string, data: unknown) => void;
  reset: () => void;
}

const initialState = {
  enabled: false,
  status: "idle" as AnalysisStatus,
  currentUrl: null,
  contentHash: null,
  language: null,
  analysis: null,
  claims: [],
  verifications: new Map<string, ClaimVerificationResult>(),
  summary: null,
  progress: { extracted: 0, verified: 0, total: 0 },
  error: null,
};

export const useAnalysisStore = create<AnalysisStore>((set) => ({
  ...initialState,

  setEnabled: (enabled) => set({ enabled }),

  startAnalysis: (url, contentHash, language) =>
    set({
      status: "extracting",
      currentUrl: url,
      contentHash,
      language,
      claims: [],
      verifications: new Map(),
      summary: null,
      progress: { extracted: 0, verified: 0, total: 0 },
      error: null,
    }),

  handleSSEEvent: (eventType, data) => {
    set((state) => {
      switch (eventType) {
        case "analysis.started":
          return { status: "extracting" };

        case "claims.extracted": {
          const payload = data as { claims: Claim[] };
          return {
            claims: payload.claims,
            progress: {
              extracted: payload.claims.length,
              verified: state.verifications.size,  // preserve existing verifications
              total: payload.claims.length
            },
            status: "verifying",
          };
        }

        case "claim.verified": {
          const payload = data as { result: ClaimVerificationResult };
          const newVerifications = new Map(state.verifications);
          // Upsert by claimId — idempotent replay safe
          newVerifications.set(payload.result.claimId, payload.result);
          return {
            verifications: newVerifications,
            progress: {
              ...state.progress,
              verified: newVerifications.size,
            },
          };
        }

        case "analysis.completed": {
          const payload = data as { summary: AnalysisSummary };
          return { summary: payload.summary, status: "complete" };
        }

        case "analysis.failed": {
          const payload = data as { message: string };
          return { status: "error", error: payload.message };
        }

        default:
          console.warn("[veridict:store] Unknown SSE event type:", eventType);
          return {};
      }
    });
  },

  reset: () => set({ ...initialState, verifications: new Map() }),
}));
