"use client";

import { useState } from "react";
import { Check, Copy, Download } from "lucide-react";
import { buildFixPrompt, buildMarkdownReport, type Finding, type ScanSummary } from "@/lib/api";
import { Button, cn, StatusSwatch, statusClass } from "./ui";

export function ReportView({ scan, findings }: { scan: ScanSummary; findings: Finding[] }) {
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [copied, setCopied] = useState(false);

  const counts = {
    Done: findings.filter((f) => f.status === "Done").length,
    Missing: findings.filter((f) => f.status === "Missing").length,
    Unverified: findings.filter((f) => f.status === "Unverified").length,
    "Not checked": findings.filter((f) => f.status === "Not checked").length,
  };
  const incomplete = counts.Unverified + counts["Not checked"];
  const repoName = scan.repo_url.replace("https://github.com/", "");
  const active = findings[selectedIdx] ?? findings[0];

  function downloadMd() {
    const blob = new Blob([buildMarkdownReport(scan, findings)], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `ai-auditor-scan-${scan.id}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function copyPrompt(f: Finding) {
    await navigator.clipboard.writeText(buildFixPrompt(f));
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <section className="border border-line bg-white">
      <div className="border-b border-line bg-mist px-6 py-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-[24px] font-semibold leading-tight text-ink">{repoName}</h2>
            <p className="mt-1 text-xs text-slateMuted">
              {counts.Missing} issues need fixing. {incomplete} checks could not be completed. ({counts.Done}/{findings.length} Done)
            </p>
          </div>
          <button
            type="button"
            onClick={downloadMd}
            className="inline-flex items-center gap-1.5 rounded-[6px] border border-line bg-white px-3 py-1.5 text-xs font-medium text-ink hover:border-cobalt focus:outline-none focus:ring-2 focus:ring-cobalt"
          >
            <Download className="h-3.5 w-3.5" /> Markdown
          </button>
        </div>

        <div className="mt-4 flex flex-wrap gap-1" role="list" aria-label="Coverage map">
          {findings.map((f, i) => (
            <button
              key={`${f.check}-${i}`}
              type="button"
              onClick={() => setSelectedIdx(i)}
              aria-label={`${f.check}: ${f.status}`}
              title={`${f.check} (${f.status})`}
              className={cn(
                "h-6 w-5 transition-transform focus:outline-none focus:ring-2 focus:ring-cobalt focus:ring-offset-1",
                statusClass(f.status),
                i === selectedIdx && "ring-2 ring-cobalt ring-offset-1"
              )}
            />
          ))}
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-4 text-xs text-slateMuted">
          {(["Done", "Missing", "Unverified", "Not checked"] as const).map((label) => (
            <span key={label} className="inline-flex items-center gap-1.5">
              <StatusSwatch status={label} />
              <span>{label} {counts[label]}</span>
            </span>
          ))}
        </div>
      </div>

      {active && (
        <div className="grid grid-cols-1 divide-y divide-line md:grid-cols-12 md:divide-x md:divide-y-0">
          <div className="max-h-[540px] divide-y divide-line overflow-y-auto md:col-span-5">
            {findings.map((f, i) => (
              <button
                key={`${f.check}-${i}`}
                type="button"
                onClick={() => setSelectedIdx(i)}
                className={cn(
                  "flex w-full items-start justify-between gap-3 px-4 py-3 text-left hover:bg-mist focus:outline-none focus:ring-2 focus:ring-inset focus:ring-cobalt",
                  i === selectedIdx && "border-l-2 border-l-cobalt bg-mist"
                )}
              >
                <div className="flex min-w-0 items-start gap-2.5">
                  <StatusSwatch status={f.status} />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-ink">{f.check}</p>
                    <p className="truncate font-mono text-xs text-slateMuted">
                      {f.file ? `${f.file}${f.line ? `:${f.line}` : ""}` : f.status}
                    </p>
                  </div>
                </div>
                <span className="shrink-0 text-xs capitalize text-slateMuted">{f.severity}</span>
              </button>
            ))}
          </div>

          <div className="space-y-4 p-6 md:col-span-7">
            <div>
              <h3 className="text-[18px] font-semibold text-ink">{active.check}</h3>
              <p className="mt-1 text-xs text-slateMuted">
                Category: {active.category.replace("_", " ")} · Status: {active.status} · Severity: {active.severity}
              </p>
            </div>

            <div>
              <p className="text-xs font-semibold text-ink">Evidence</p>
              <pre className="mt-1.5 overflow-x-auto rounded-[4px] border border-line bg-mist p-3 font-mono text-xs text-ink whitespace-pre-wrap">
                {active.file ? `${active.file}${active.line ? `, line ${active.line}` : ""}\n` : ""}{active.evidence}
              </pre>
            </div>

            <div>
              <p className="text-xs font-semibold text-ink">How to fix</p>
              <p className="mt-1 text-sm text-slateMuted">{active.fix}</p>
            </div>

            {active.status !== "Done" && (
              <Button onClick={() => copyPrompt(active)}>
                {copied ? <Check className="mr-1.5 h-4 w-4" /> : <Copy className="mr-1.5 h-4 w-4" />}
                {copied ? "Copied" : "Copy fix prompt"}
              </Button>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
