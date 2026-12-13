"use client";

import type { ExplainSummary } from "@/lib/api";

export function ExplainBox({ summary }: { summary: ExplainSummary }) {
  return (
    <div className="mt-4 divide-y divide-line rounded-[4px] border border-line bg-white text-sm text-ink">
      <div className="px-4 py-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-slateMuted">Overview</p>
        <p className="mt-1 leading-relaxed text-ink">{summary.verdict}</p>
      </div>

      {summary.good.length > 0 && (
        <div className="px-4 py-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-done">What Passed</p>
          <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm leading-relaxed text-ink">
            {summary.good.map((item, i) => <li key={i}>{item}</li>)}
          </ul>
        </div>
      )}

      {summary.fix_first.length > 0 && (
        <div className="px-4 py-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-missing">Fix First</p>
          <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm leading-relaxed text-ink">
            {summary.fix_first.map((item, i) => <li key={i}>{item}</li>)}
          </ul>
        </div>
      )}

      {summary.ignore_note && (
        <div className="bg-mist px-4 py-2.5 text-xs leading-relaxed text-slateMuted">
          <span className="font-semibold text-ink">Note: </span>{summary.ignore_note}
        </div>
      )}
    </div>
  );
}
