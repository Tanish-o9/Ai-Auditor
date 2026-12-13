"use client";

import { useEffect, useState, type FormEvent } from "react";
import { signIn, signOut, useSession } from "next-auth/react";
import { ReportView } from "@/components/ReportView";
import { ScoreChart } from "@/components/ScoreChart";
import { Button, Input } from "@/components/ui";
import { checkHealth, getReport, getScan, listScans, submitScan, type Finding, type ScanSummary } from "@/lib/api";

const STEPS = ["Clone", "Scanners", "AI review", "Report"];

/** Main AI Auditor inspection workspace. */
export default function HomePage() {
  const { data: session } = useSession();
  const token = (session as { apiToken?: string } | null)?.apiToken;
  const [health, setHealth] = useState("checking...");
  const [tab, setTab] = useState<"new" | "scans">("new");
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
    if (!token || !activeScan || (activeScan.status !== "queued" && activeScan.status !== "running")) return;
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
      setError(err instanceof Error ? err.message : "Could not start scan. Check the GitHub URL and try again.");
    } finally {
      setSubmitting(false);
    }
  }

  async function selectScan(scan: ScanSummary) {
    if (!token) return;
    setActiveScan(scan);
    setFindings(scan.status === "done" ? await getReport(scan.id, token) : []);
    setTab("new");
  }

  return (
    <div className="min-h-screen bg-white text-ink">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-3">
          <div className="flex items-center gap-4">
            <span className="text-base font-semibold text-ink">AI Auditor</span>
            <span className="font-mono text-xs text-slateMuted">API: {health}</span>
          </div>
          <nav className="flex items-center gap-5 text-sm">
            {token && (
              <>
                <button type="button" onClick={() => setTab("scans")} className={tab === "scans" ? "font-medium text-cobalt" : "text-slateMuted hover:text-ink"}>
                  Scans
                </button>
                <button type="button" onClick={() => { setTab("new"); setActiveScan(null); }} className={tab === "new" ? "font-medium text-cobalt" : "text-slateMuted hover:text-ink"}>
                  New scan
                </button>
              </>
            )}
            {session ? (
              <button type="button" onClick={() => signOut()} className="text-slateMuted hover:text-ink">Sign out</button>
            ) : (
              <Button onClick={() => signIn("github")}>Sign in with GitHub</Button>
            )}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-6 py-8">
        {!token ? (
          <div className="max-w-lg border border-line bg-mist p-6">
            <h1 className="text-[24px] font-semibold text-ink">AI App Inspection</h1>
            <p className="mt-1 text-sm text-slateMuted">Sign in with GitHub to inspect repositories and view your scan reports.</p>
          </div>
        ) : tab === "scans" ? (
          <ScoreChart scans={scans} onSelect={selectScan} />
        ) : (
          <>
            <section className="max-w-2xl space-y-3">
              <h1 className="text-[24px] font-semibold text-ink">New scan</h1>
              <form onSubmit={onSubmit} className="flex flex-col gap-3 sm:flex-row">
                <Input placeholder="Paste a GitHub repo link (https://github.com/user/repo)" value={repoUrl} onChange={(e) => setRepoUrl(e.target.value)} required />
                <Button type="submit" disabled={submitting} className="shrink-0">
                  {submitting ? "Starting..." : "Start scan"}
                </Button>
              </form>
              {error && <p className="text-xs text-missing">{error}</p>}
            </section>
            {activeScan && (activeScan.status === "queued" || activeScan.status === "running") && (
              <section className="max-w-md border border-line bg-mist p-4">
                <p className="text-xs font-semibold text-ink">Scan #{activeScan.id} — {activeScan.status}</p>
                <ul className="mt-2 space-y-1 text-xs text-slateMuted">
                  {STEPS.map((step, idx) => (
                    <li key={step}>
                      {activeScan.status === "running" && idx <= 1 ? "[running]" : "[pending]"} {step}
                    </li>
                  ))}
                </ul>
              </section>
            )}
            {activeScan?.status === "failed" && (
              <div className="border border-missing bg-white p-4 text-xs text-missing">
                Scan failed: {activeScan.error}. Verify the repository URL is public or accessible and try again.
              </div>
            )}

            {activeScan?.status === "done" && <ReportView scan={activeScan} findings={findings} />}
            {!activeScan && scans.length > 0 && <ScoreChart scans={scans.slice(0, 5)} onSelect={selectScan} />}
          </>
        )}
      </main>
    </div>
  );
}
