"use client";

import { useState, type FormEvent } from "react";
import { runAttackTests, runRagEval, type RagSample } from "@/lib/api";
import { Button, Input } from "./ui";

export function ExtrasPanel({
  scanId,
  token,
  onUpdated,
}: {
  scanId: number;
  token: string;
  onUpdated: () => Promise<void>;
}) {
  const [open, setOpen] = useState<"none" | "attack" | "rag">("none");
  const [chatUrl, setChatUrl] = useState("");
  const [owns, setOwns] = useState(false);
  const [ragJson, setRagJson] = useState('[{"question":"","answer":"","contexts":[""],"expected_answer":""}]');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  async function onAttack(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMsg(null);
    try {
      const res = await runAttackTests(scanId, chatUrl, owns, token);
      await onUpdated();
      setMsg(`Added ${res.length} attack probe findings.`);
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Attack test failed");
    } finally {
      setBusy(false);
    }
  }

  async function onRag(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMsg(null);
    try {
      const samples = JSON.parse(ragJson) as RagSample[];
      const res = await runRagEval(scanId, samples, token);
      await onUpdated();
      setMsg(`Added ${res.length} RAG evaluation findings.`);
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Invalid RAG JSON or request failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="border-t border-line bg-mist px-6 py-4">
      <div className="flex flex-wrap items-center gap-3 text-xs">
        <span className="font-semibold text-ink">Optional v2 checks:</span>
        <button type="button" onClick={() => setOpen(open === "attack" ? "none" : "attack")} className="font-medium text-cobalt hover:underline">
          Run Attack Probes
        </button>
        <button type="button" onClick={() => setOpen(open === "rag" ? "none" : "rag")} className="font-medium text-cobalt hover:underline">
          Run RAG Eval
        </button>
        {msg && <span className="text-slateMuted">{msg}</span>}
      </div>

      {open === "attack" && (
        <form onSubmit={onAttack} className="mt-3 max-w-xl space-y-2">
          <Input placeholder="http://localhost:8001/chat" value={chatUrl} onChange={(e) => setChatUrl(e.target.value)} required />
          <label className="flex items-center gap-2 text-xs text-ink">
            <input type="checkbox" checked={owns} onChange={(e) => setOwns(e.target.checked)} />
            I confirm I own or have permission to test this chat API.
          </label>
          <Button type="submit" disabled={busy || !owns}>{busy ? "Running..." : "Run Probes"}</Button>
        </form>
      )}

      {open === "rag" && (
        <form onSubmit={onRag} className="mt-3 max-w-xl space-y-2">
          <textarea
            rows={4}
            value={ragJson}
            onChange={(e) => setRagJson(e.target.value)}
            className="w-full rounded-[4px] border border-line bg-white p-2 font-mono text-xs text-ink focus:border-cobalt focus:outline-none"
          />
          <Button type="submit" disabled={busy}>{busy ? "Evaluating..." : "Evaluate RAG"}</Button>
        </form>
      )}
    </div>
  );
}
