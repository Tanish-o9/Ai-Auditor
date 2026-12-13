"use client";

import { useState } from "react";
import { Check, Copy, Download } from "lucide-react";
import { buildFixPrompt, buildMarkdownReport, type Finding, type ScanSummary } from "@/lib/api";
import { Badge, Button, Card } from "./ui";

const CATEGORIES = ["security", "ai_quality", "production_readiness"] as const;

export function ReportView({ scan, findings }: { scan: ScanSummary; findings: Finding[] }) {
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);

  function downloadMd() {
    const blob = new Blob([buildMarkdownReport(scan, findings)], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `ai-auditor-scan-${scan.id}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function copyPrompt(f: Finding, idx: number) {
    await navigator.clipboard.writeText(buildFixPrompt(f));
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 1500);
  }

  return (
    <Card className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">Scan #{scan.id} Report</h2>
          <p className="text-xs text-slate-400">{scan.repo_url}</p>
        </div>
        <div className="flex items-center gap-3">
          <span className="rounded-lg bg-slate-950 px-3 py-1.5 font-mono text-sm font-bold text-indigo-400">
            {findings.filter((f) => f.status === "Done").length} / {findings.length} Done
          </span>
          <Button onClick={downloadMd} className="bg-slate-800 hover:bg-slate-700">
            <Download className="mr-1.5 h-4 w-4" /> Markdown
          </Button>
        </div>
      </div>

      {CATEGORIES.map((cat) => {
        const group = findings.filter((f) => f.category === cat);
        if (group.length === 0) return null;
        return (
          <div key={cat} className="space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              {cat.replace("_", " ")}
            </h3>
            {group.map((f, i) => {
              const key = findings.indexOf(f);
              return (
                <div key={`${cat}-${i}`} className="rounded-lg border border-slate-800 bg-slate-950 p-3 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono font-medium text-slate-100">{f.check}</span>
                    <div className="flex items-center gap-2">
                      <Badge status={f.status} />
                      {f.status !== "Done" && (
                        <button
                          type="button"
                          onClick={() => copyPrompt(f, key)}
                          className="inline-flex items-center gap-1 rounded border border-slate-700 px-2 py-0.5 text-xs text-slate-300 hover:bg-slate-800"
                        >
                          {copiedIdx === key ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
                          Fix Prompt
                        </button>
                      )}
                    </div>
                  </div>
                  {f.file && (
                    <p className="mt-1 font-mono text-xs text-indigo-300">
                      {f.file}{f.line ? `:${f.line}` : ""}
                    </p>
                  )}
                  <p className="mt-1 text-xs text-slate-300">{f.evidence}</p>
                </div>
              );
            })}
          </div>
        );
      })}
    </Card>
  );
}
