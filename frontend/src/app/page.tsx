"use client";

import { useEffect, useState, type FormEvent } from "react";
import { signIn, signOut, useSession } from "next-auth/react";
import { ReportView } from "@/components/ReportView";
import { ACTIVE_STATES, ScanProgress } from "@/components/ScanProgress";
import { ScoreChart } from "@/components/ScoreChart";
import { Button, Input } from "@/components/ui";
import { checkHealth, deleteScan, getReport, getScan, listScans, saveGithubToken, submitScan, type Finding, type ScanSummary } from "@/lib/api";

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
  const [showTokenBox, setShowTokenBox] = useState(false);
  const [ghToken, setGhToken] = useState("");
  const [tokenMsg, setTokenMsg] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const poll = () => {
      checkHealth()
        .then((d) => { if (active) setHealth(d.status); })
        .catch(() => {
          if (active) {
            setHealth("waking up...");
            setTimeout(() => { if (active) poll(); }, 3000);
          }
        });
    };
    poll();
    return () => { active = false; };
  }, []);
  useEffect(() => { if (token) listScans(token).then(setScans).catch(() => {}); }, [token]);

  useEffect(() => {
    if (!token || !activeScan || !ACTIVE_STATES.has(activeScan.status)) return;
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
      } catch { clearInterval(timer); }
    }, 1000);
    return () => clearInterval(timer);
  }, [activeScan, token]);

  async function startScan(url: string) {
    if (!token) return;
    setError(null);
    setSubmitting(true);
    setActiveScan(null);
    setFindings([]);
    setTab("new");
    try {
      const created = await submitScan(url, token);
      setActiveScan(await getScan(created.scan_id, token));
      setScans(await listScans(token));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start scan. Check the GitHub URL.");
    } finally { setSubmitting(false); }
  }

  async function selectScan(scan: ScanSummary) {
    if (!token) return;
    setActiveScan(scan);
    setFindings(scan.status === "done" ? await getReport(scan.id, token) : []);
    setTab("new");
  }

  async function handleDelete(scanId: number) {
    if (!token) return;
    await deleteScan(scanId, token);
    if (activeScan?.id === scanId) { setActiveScan(null); setFindings([]); }
    setScans(await listScans(token));
  }

  async function handleSaveToken(e: FormEvent) {
    e.preventDefault();
    if (!token || !ghToken.trim()) return;
    await saveGithubToken(ghToken.trim(), token);
    setGhToken("");
    setTokenMsg("Encrypted token saved.");
    setTimeout(() => { setTokenMsg(null); setShowTokenBox(false); }, 1200);
  }

  return (
    <div className="min-h-screen bg-white text-ink">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-3">
          <div className="flex items-center gap-4">
            <span className="text-base font-semibold text-ink">AI Auditor</span>
            <span className="font-mono text-xs text-slateMuted">API: {health}</span>
          </div>
          <nav className="flex flex-wrap items-center gap-4 text-sm">
            {token && (
              <>
                <button type="button" onClick={() => setTab("scans")} className={tab === "scans" ? "font-medium text-cobalt" : "text-slateMuted hover:text-ink"}>Scans</button>
                <button type="button" onClick={() => { setTab("new"); setActiveScan(null); }} className={tab === "new" ? "font-medium text-cobalt" : "text-slateMuted hover:text-ink"}>New scan</button>
                <button type="button" onClick={() => setShowTokenBox(!showTokenBox)} className="text-slateMuted hover:text-ink">Private Token</button>
              </>
            )}
            {session ? <button type="button" onClick={() => signOut()} className="text-slateMuted hover:text-ink">Sign out</button> : <Button onClick={() => signIn("github")}>Sign in with GitHub</Button>}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-6 py-8">
        {showTokenBox && token && (
          <form onSubmit={handleSaveToken} className="flex max-w-xl flex-wrap items-center gap-2 border border-line bg-mist p-3">
            <Input type="password" placeholder="Read-only GitHub token for private repos" value={ghToken} onChange={(e) => setGhToken(e.target.value)} className="flex-1" />
            <Button type="submit">Save</Button>
            {tokenMsg && <span className="text-xs text-done">{tokenMsg}</span>}
          </form>
        )}
        {!token ? (
          <div className="max-w-lg border border-line bg-mist p-6">
            <h1 className="text-[24px] font-semibold text-ink">AI App Inspection</h1>
            <p className="mt-1 text-sm text-slateMuted">Sign in with GitHub to inspect repositories and view your scan reports.</p>
          </div>
        ) : tab === "scans" ? (
          <ScoreChart scans={scans} onSelect={selectScan} onRescan={(u) => { setRepoUrl(u); startScan(u); }} onDelete={handleDelete} />
        ) : (
          <>
            <section className="max-w-2xl space-y-3">
              <h1 className="text-[24px] font-semibold text-ink">New scan</h1>
              <form onSubmit={(e) => { e.preventDefault(); startScan(repoUrl); }} className="flex flex-col gap-3 sm:flex-row">
                <Input placeholder="Paste a GitHub repo link (https://github.com/user/repo)" value={repoUrl} onChange={(e) => setRepoUrl(e.target.value)} required />
                <Button type="submit" disabled={submitting} className="shrink-0">{submitting ? "Starting..." : "Start scan"}</Button>
              </form>
              {error && <p className="text-xs text-missing">{error}</p>}
            </section>
            {(submitting || (activeScan && ACTIVE_STATES.has(activeScan.status))) && (
              <ScanProgress scan={activeScan} submitting={submitting} />
            )}
            {activeScan?.status === "failed" && <div className="border border-missing bg-white p-4 text-xs text-missing">Scan failed: {activeScan.error}. Verify the repository URL is accessible and try again.</div>}
            {activeScan?.status === "done" && <ReportView scan={activeScan} findings={findings} token={token} onRescan={(u) => { setRepoUrl(u); startScan(u); }} onRefresh={async () => { setFindings(await getReport(activeScan.id, token)); setScans(await listScans(token)); }} />}
            {!activeScan && scans.length > 0 && <ScoreChart scans={scans.slice(0, 5)} onSelect={selectScan} onRescan={(u) => { setRepoUrl(u); startScan(u); }} onDelete={handleDelete} />}
          </>
        )}
      </main>
    </div>
  );
}
