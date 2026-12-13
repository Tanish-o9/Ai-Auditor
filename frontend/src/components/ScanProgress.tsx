"use client";

import type { ScanSummary } from "@/lib/api";

const STEPS = [
  { key: "cloning", label: "Clone" },
  { key: "scanning", label: "Scanners" },
  { key: "ai_review", label: "AI review" },
  { key: "done", label: "Report" },
];

export const ACTIVE_STATES = new Set(["queued", "cloning", "scanning", "ai_review", "running"]);

export function ScanProgress({ scan }: { scan: ScanSummary }) {
  const activeStepIdx = STEPS.findIndex((s) => s.key === scan.status);
  return (
    <section className="max-w-md border border-line bg-mist p-4">
      <p className="text-xs font-semibold text-ink">Scan #{scan.id} — {scan.status}</p>
      <ul className="mt-2 space-y-1 text-xs text-slateMuted">
        {STEPS.map((s, idx) => (
          <li key={s.key} className={idx === activeStepIdx ? "font-medium text-cobalt" : idx < activeStepIdx ? "text-done" : ""}>
            {idx < activeStepIdx ? "[done]" : idx === activeStepIdx ? "[running]" : "[pending]"} {s.label}
          </li>
        ))}
      </ul>
    </section>
  );
}
