"use client";

import { useRef, useState } from "react";
import { Check, Copy, Download, RotateCw, Sparkles } from "lucide-react";
import { buildCompleteFixPrompt, downloadMarkdownFile, explainScan, type ExplainSummary, type Finding, type ScanSummary } from "@/lib/api";
import { ExplainBox } from "./ExplainBox";
import { ExtrasPanel } from "./ExtrasPanel";
import { FixPromptBox } from "./FixPromptBox";
import { Button, cn, StatusSwatch, statusClass } from "./ui";

const SEV_RANK: Record<string, number> = { high: 0, critical: 0, medium: 1, low: 2, info: 3 };

export function ReportView({
  scan, findings, token, onRescan, onRefresh,
}: {
  scan: ScanSummary; findings: Finding[]; token: string; onRescan: (repoUrl: string) => void; onRefresh: () => Promise<void>;
}) {
  const [filter, setFilter] = useState<string>("All");
  const [catFilter, setCatFilter] = useState<string>("All");
  const [query, setQuery] = useState("");
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [copied, setCopied] = useState<"one" | "all" | null>(null);
  const [summary, setSummary] = useState<ExplainSummary | null>(null);
  const [explaining, setExplaining] = useState(false);
  const detailRef = useRef<HTMLDivElement | null>(null);

  const sorted = [...findings].sort((a, b) => (SEV_RANK[a.severity] ?? 9) - (SEV_RANK[b.severity] ?? 9));
  const q = query.trim().toLowerCase();
  const visible = sorted.filter(
    (f) =>
      (filter === "All" || f.status === filter) &&
      (catFilter === "All" || f.category === catFilter) &&
      (!q || `${f.check} ${f.file ?? ""} ${f.evidence}`.toLowerCase().includes(q))
  );
  const active = visible[selectedIdx] ?? visible[0];

  function selectFinding(idx: number) {
    setSelectedIdx(idx);
    if (typeof window !== "undefined" && window.innerWidth < 768) {
      detailRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }
  const counts = {
    Done: findings.filter((f) => f.status === "Done").length,
    Missing: findings.filter((f) => f.status === "Missing").length,
    Unverified: findings.filter((f) => f.status === "Unverified").length,
    "Not checked": findings.filter((f) => f.status === "Not checked").length,
  };

  async function copyText(text: string, mode: "one" | "all") {
    await navigator.clipboard.writeText(text);
    setCopied(mode);
    setTimeout(() => setCopied(null), 1500);
  }

  async function handleExplain() {
    setExplaining(true);
    try {
      setSummary(await explainScan(scan.id, token));
    } finally { setExplaining(false); }
  }

  const allMissingPrompt = buildCompleteFixPrompt(scan.repo_url, sorted);

  return (
    <section className="border border-line bg-white">
      <div className="border-b border-line bg-mist px-6 py-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-[24px] font-semibold leading-tight text-ink">{scan.repo_url.replace("https://github.com/", "")}</h2>
            <p className="mt-1 text-xs text-slateMuted">
              {counts.Missing} issues need fixing. {counts.Unverified + counts["Not checked"]} checks incomplete. ({counts.Done}/{findings.length} Done)
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button onClick={handleExplain} disabled={explaining} className="px-3 py-1.5 text-xs">
              <Sparkles className="mr-1 h-3.5 w-3.5" /> {explaining ? "Explaining..." : "Explain Report"}
            </Button>
            {counts.Missing > 0 && (
              <button type="button" onClick={() => copyText(allMissingPrompt, "all")} className="inline-flex items-center gap-1 rounded-[6px] border border-line bg-white px-2.5 py-1.5 text-xs font-medium text-ink hover:border-cobalt">
                {copied === "all" ? <Check className="h-3.5 w-3.5 text-done" /> : <Copy className="h-3.5 w-3.5" />}
                {copied === "all" ? "Copied all" : "Copy all missing"}
              </button>
            )}
            <button type="button" onClick={() => onRescan(scan.repo_url)} className="inline-flex items-center gap-1 rounded-[6px] border border-line bg-white px-2.5 py-1.5 text-xs font-medium text-ink hover:border-cobalt">
              <RotateCw className="h-3.5 w-3.5" /> Re-scan
            </button>
            <button type="button" onClick={() => downloadMarkdownFile(scan, findings)} className="inline-flex items-center gap-1 rounded-[6px] border border-line bg-white px-2.5 py-1.5 text-xs font-medium text-ink hover:border-cobalt">
              <Download className="h-3.5 w-3.5" /> Markdown
            </button>
          </div>
        </div>
        {summary && <ExplainBox summary={summary} />}
        <div className="mt-4 flex flex-wrap gap-1" role="list" aria-label="Coverage map">
          {visible.map((f, i) => (
            <button key={`${f.check}-${i}`} type="button" onClick={() => setSelectedIdx(i)} aria-label={`${f.check}: ${f.status}`} title={`${f.check} (${f.status})`}
              className={cn("h-6 w-5 focus:outline-none focus:ring-2 focus:ring-cobalt", statusClass(f.status), i === selectedIdx && "ring-2 ring-cobalt ring-offset-1")} />
          ))}
        </div>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            {(["All", "Missing", "Done", "Unverified", "Not checked"] as const).map((label) => (
              <button key={label} type="button" onClick={() => { setFilter(label); setSelectedIdx(0); }}
                className={cn("inline-flex items-center gap-1.5 rounded-[4px] border px-2 py-0.5", filter === label ? "border-cobalt bg-white font-medium text-cobalt" : "border-transparent text-slateMuted hover:text-ink")}>
                {label !== "All" && <StatusSwatch status={label} />}
                <span>{label} {label === "All" ? findings.length : counts[label]}</span>
              </button>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <select value={catFilter} onChange={(e) => { setCatFilter(e.target.value); setSelectedIdx(0); }}
              className="rounded-[4px] border border-line bg-white px-2 py-1 text-xs text-ink focus:border-cobalt focus:outline-none">
              <option value="All">All categories</option>
              <option value="security">Security</option>
              <option value="ai_quality">AI Quality</option>
              <option value="production_readiness">Prod Readiness</option>
            </select>
            <input value={query} onChange={(e) => { setQuery(e.target.value); setSelectedIdx(0); }} placeholder="Search check or file..."
              className="w-44 rounded-[4px] border border-line bg-white px-2.5 py-1 text-xs text-ink placeholder:text-slateMuted focus:border-cobalt focus:outline-none" />
          </div>
        </div>
      </div>

      {visible.length === 0 ? (
        <div className="p-6 text-xs text-slateMuted">
          No findings match the current filter.{" "}
          <button type="button" onClick={() => { setFilter("All"); setCatFilter("All"); setQuery(""); setSelectedIdx(0); }} className="font-medium text-cobalt hover:underline">
            Reset filters
          </button>
        </div>
      ) : active && (
        <div className="grid grid-cols-1 divide-y divide-line md:grid-cols-12 md:divide-x md:divide-y-0">
          <div className="max-h-[520px] divide-y divide-line overflow-y-auto md:col-span-5">
            {visible.map((f, i) => (
              <button key={`${f.check}-${i}`} type="button" onClick={() => selectFinding(i)}
                className={cn("flex w-full items-start justify-between gap-3 px-4 py-3 text-left hover:bg-mist", i === selectedIdx && "border-l-2 border-l-cobalt bg-mist")}>
                <div className="flex min-w-0 items-start gap-2.5">
                  <StatusSwatch status={f.status} />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-ink">{f.check}</p>
                    <p className="truncate font-mono text-xs text-slateMuted">{f.file ? `${f.file}${f.line ? `:${f.line}` : ""}` : f.status}</p>
                  </div>
                </div>
                <span className="shrink-0 text-xs capitalize text-slateMuted">{f.severity}</span>
              </button>
            ))}
          </div>
          <div ref={detailRef} className="space-y-4 p-6 md:col-span-7">
            <div>
              <h3 className="text-[18px] font-semibold text-ink">{active.check}</h3>
              <p className="mt-1 text-xs text-slateMuted">Category: {active.category.replace("_", " ")} · Status: {active.status} · Severity: {active.severity}</p>
            </div>
            <div>
              <p className="text-xs font-semibold text-ink">Evidence</p>
              <pre className="mt-1.5 overflow-x-auto whitespace-pre-wrap rounded-[4px] border border-line bg-mist p-3 font-mono text-xs text-ink">
                {active.file ? `${active.file}${active.line ? `, line ${active.line}` : ""}\n` : ""}{active.evidence}
              </pre>
            </div>
            <div>
              <p className="text-xs font-semibold text-ink">How to fix</p>
              <p className="mt-1 text-sm text-slateMuted">{active.fix}</p>
            </div>
            <FixPromptBox active={active} repoUrl={scan.repo_url} findings={sorted} />
          </div>
        </div>
      )}
      <ExtrasPanel scanId={scan.id} token={token} onUpdated={onRefresh} />
    </section>
  );
}
