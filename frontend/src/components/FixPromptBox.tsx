"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { buildCompleteFixPrompt, buildFixPrompt, type Finding } from "@/lib/api";
import { Button } from "./ui";

export function FixPromptBox({
  active,
  repoUrl,
  findings,
}: {
  active: Finding;
  repoUrl: string;
  findings: Finding[];
}) {
  const [copied, setCopied] = useState<"one" | "all" | null>(null);
  const [showAll, setShowAll] = useState(false);

  const singlePrompt = buildFixPrompt(active);
  const completePrompt = buildCompleteFixPrompt(repoUrl, findings);
  const missingCount = findings.filter((f) => f.status === "Missing").length;

  async function copy(text: string, mode: "one" | "all") {
    await navigator.clipboard.writeText(text);
    setCopied(mode);
    setTimeout(() => setCopied(null), 1500);
  }

  return (
    <div className="space-y-4">
      {active.status !== "Done" && (
        <div>
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-semibold text-ink">Fix Prompt (This Error)</p>
            <Button onClick={() => copy(singlePrompt, "one")} className="px-3 py-1 text-xs">
              {copied === "one" ? <Check className="mr-1 h-3.5 w-3.5" /> : <Copy className="mr-1 h-3.5 w-3.5" />}
              {copied === "one" ? "Copied" : "Copy fix prompt"}
            </Button>
          </div>
          <pre className="mt-1.5 overflow-x-auto whitespace-pre-wrap rounded-[4px] border border-line bg-mist p-3 font-mono text-xs text-ink">
            {singlePrompt}
          </pre>
        </div>
      )}

      {missingCount > 0 && (
        <div className="border-t border-line pt-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <button type="button" onClick={() => setShowAll(!showAll)} className="text-xs font-semibold text-cobalt hover:underline">
              {showAll ? "Hide" : "Show"} Complete Fix Prompt ({missingCount} Missing)
            </button>
            <button type="button" onClick={() => copy(completePrompt, "all")} className="inline-flex items-center gap-1 rounded-[6px] border border-line bg-white px-2.5 py-1 text-xs font-medium text-ink hover:border-cobalt">
              {copied === "all" ? <Check className="h-3.5 w-3.5 text-done" /> : <Copy className="h-3.5 w-3.5" />}
              {copied === "all" ? "Copied complete" : "Copy complete prompt"}
            </button>
          </div>
          {showAll && (
            <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap rounded-[4px] border border-line bg-mist p-3 font-mono text-xs text-ink">
              {completePrompt}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}
