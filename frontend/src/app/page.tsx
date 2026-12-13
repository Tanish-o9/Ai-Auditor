"use client";

import { useEffect, useState, type FormEvent } from "react";
import { signIn, signOut, useSession } from "next-auth/react";
import { ReportView } from "@/components/ReportView";
import { ScoreChart } from "@/components/ScoreChart";
import { Button, Card, Input } from "@/components/ui";
import {
  checkHealth,
  getReport,
  getScan,
  listScans,
  submitScan,
  type Finding,
  type ScanSummary,
} from "@/lib/api";

/** Main AI Auditor dashboard page. */
export default function HomePage() {
  const { data: session } = useSession();
  const token = (session as { apiToken?: string } | null)?.apiToken;
  const [health, setHealth] = useState("checking...");
  const [repoUrl, setRepoUrl] = useState("");
  const [scans, setScans] = useState<ScanSummary[]>([]);
  const [activeScan, setActiveScan] = useState<ScanSummary | null>(null);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    checkHealth().then((d) => setHealth(d.status)).catch(() => setHealth("unreachable"));
  }, []);

  useEffect(() => {
    if (token) listScans(token).then(setScans).catch(() => {});
  }, [token]);

  useEffect(() => {
    if (!token || !activeScan || (activeScan.status !== "queued" && activeScan.status !== "running")) {
      return;
    }
    const timer = setInterval(async () => {
      try {
        const updated = await getScan(activeScan.id, token);
        setActiveScan(updated);
        if (updated.status === "done") {
          setFindings(await getReport(updated.id, token));
          setScans(await listScans(token));
        } else if (updated.status === "failed") {
          setScans(await listScans(token));
        }
      } catch {
        clearInterval(timer);
      }
    }, 2000);
    return () => clearInterval(timer);
  }, [activeScan, token]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    setSubmitting(true);
    try {
      const created = await submitScan(repoUrl, token);
      setActiveScan(await getScan(created.scan_id, token));
      setFindings([]);
      setScans(await listScans(token));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Scan failed");
    } finally {
      setSubmitting(false);
    }
  }

  async function selectScan(scan: ScanSummary) {
    if (!token) return;
    setActiveScan(scan);
    setFindings(scan.status === "done" ? await getReport(scan.id, token) : []);
  }

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold tracking-tight">AI Auditor</h1>
        <div className="flex items-center gap-3">
          <span className="rounded-full border border-slate-800 bg-slate-900 px-3 py-1 font-mono text-xs text-emerald-400">
            API: {health}
          </span>
          {session ? (
            <Button onClick={() => signOut()} className="bg-slate-800 hover:bg-slate-700">Sign out</Button>
          ) : (
            <Button onClick={() => signIn("github")}>Sign in with GitHub</Button>
          )}
        </div>
      </div>

      {!token ? (
        <Card>
          <p className="text-sm text-slate-300">Sign in with GitHub to audit repositories and view your scan history.</p>
        </Card>
      ) : (
        <>
          <Card>
            <form onSubmit={onSubmit} className="flex flex-col gap-3 sm:flex-row">
              <Input placeholder="https://github.com/user/repo" value={repoUrl} onChange={(e) => setRepoUrl(e.target.value)} required />
              <Button type="submit" disabled={submitting}>{submitting ? "Queuing..." : "Audit Repo"}</Button>
            </form>
            {error && <p className="mt-2 text-xs text-rose-400">{error}</p>}
            {activeScan && (activeScan.status === "queued" || activeScan.status === "running") && (
              <p className="mt-3 text-xs text-indigo-300">Scan #{activeScan.id}: {activeScan.status}...</p>
            )}
            {activeScan?.status === "failed" && <p className="mt-3 text-xs text-rose-400">Scan failed: {activeScan.error}</p>}
          </Card>

          <ScoreChart scans={scans} />
          {activeScan?.status === "done" && <ReportView scan={activeScan} findings={findings} />}

          {scans.length > 0 && (
            <Card className="space-y-2">
              <h2 className="text-sm font-semibold text-slate-200">Scan History</h2>
              {scans.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => selectScan(s)}
                  className="flex w-full items-center justify-between rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-left text-xs hover:border-slate-700"
                >
                  <span className="truncate font-mono text-slate-200">#{s.id} {s.repo_url}</span>
                  <span className="ml-3 shrink-0 font-mono text-slate-400">{s.status} {s.status === "done" ? `(${s.done_count}/${s.total_count} Done)` : ""}</span>
                </button>
              ))}
            </Card>
          )}
        </>
      )}
    </main>
  );
}
