"use client";

import type { ScanSummary } from "@/lib/api";

const STEPS = [
  { key: "queued", label: "Queue", desc: "Preparing scan job..." },
  { key: "cloning", label: "Clone Repo", desc: "Shallow cloning repository and checking size..." },
  { key: "scanning", label: "Scanners", desc: "Running Bandit, Gitleaks, OSV-Scanner, pip-audit, npm audit..." },
  { key: "ai_review", label: "AI Review", desc: "Splitting code with Tree-sitter and running 3 AI agents..." },
  { key: "done", label: "Report", desc: "Finalizing report and saving findings..." },
];

export const ACTIVE_STATES = new Set(["queued", "cloning", "scanning", "ai_review", "running"]);

export function ScanProgress({ scan, submitting }: { scan: ScanSummary | null; submitting: boolean }) {
  const status = submitting && !scan ? "queued" : scan?.status ?? "queued";
  const activeIdx = Math.max(0, STEPS.findIndex((s) => s.key === status));
  const current = STEPS[activeIdx] ?? STEPS[0];

  return (
    <section className="border border-line bg-mist p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold text-ink">
          {scan?.id ? `Scan #${scan.id}` : "Starting scan"} — {current.label}
        </p>
        <span className="font-mono text-xs text-cobalt">{current.desc}</span>
      </div>

      <div className="mt-4 grid grid-cols-5 gap-2">
        {STEPS.map((s, idx) => {
          const isDone = idx < activeIdx;
          const isActive = idx === activeIdx;
          return (
            <div key={s.key} className="space-y-1.5">
              <div
                className={
                  isDone
                    ? "h-1.5 bg-done"
                    : isActive
                    ? "h-1.5 animate-pulse bg-cobalt"
                    : "h-1.5 bg-line"
                }
              />
              <p
                className={
                  isDone
                    ? "text-xs font-medium text-done"
                    : isActive
                    ? "text-xs font-semibold text-cobalt"
                    : "text-xs text-slateMuted"
                }
              >
                {idx + 1}. {s.label}
              </p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
