export interface Finding {
  check: string;
  category: string;
  status: string;
  severity: string;
  file: string | null;
  line: number | null;
  evidence: string;
  fix: string;
}

export interface ScanSummary {
  id: number;
  repo_url: string;
  status: string;
  score: number;
  done_count: number;
  total_count: number;
  error: string | null;
  created_at: string;
}

export interface RagSample {
  question: string;
  answer: string;
  contexts: string[];
  expected_answer: string;
}

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function request<T>(path: string, token?: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = { ...(init?.headers as Record<string, string>) };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(`${API_URL}${path}`, { ...init, headers });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `HTTP ${res.status}`);
  }
  return (res.status === 204 ? undefined : res.json()) as Promise<T>;
}

export const checkHealth = () => request<{ status: string }>("/health");
export const listScans = (token: string) => request<ScanSummary[]>("/scans", token);
export const getScan = (id: number, token: string) => request<ScanSummary>(`/scans/${id}`, token);
export const getReport = (id: number, token: string) => request<Finding[]>(`/scans/${id}/report`, token);
export const deleteScan = (id: number, token: string) => request<void>(`/scans/${id}`, token, { method: "DELETE" });

export const submitScan = (repoUrl: string, token: string) =>
  request<{ scan_id: number; status: string }>("/scans", token, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ repo_url: repoUrl }),
  });

export const saveGithubToken = (accessToken: string, token: string) =>
  request<void>("/auth/github-token", token, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ access_token: accessToken }),
  });

export const runAttackTests = (id: number, chatUrl: string, ownsTarget: boolean, token: string) =>
  request<Finding[]>(`/scans/${id}/attack-tests`, token, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ chat_url: chatUrl, owns_target: ownsTarget }),
  });

export const runRagEval = (id: number, samples: RagSample[], token: string) =>
  request<Finding[]>(`/scans/${id}/rag-eval`, token, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ samples }),
  });

export interface ExplainSummary {
  verdict: string;
  good: string[];
  fix_first: string[];
  ignore_note: string;
}

export const explainScan = (id: number, token: string) =>
  request<ExplainSummary>(`/scans/${id}/explain`, token, { method: "POST" });

export function downloadMarkdownFile(scan: ScanSummary, findings: Finding[]): void {
  const blob = new Blob([buildMarkdownReport(scan, findings)], { type: "text/markdown" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `ai-auditor-scan-${scan.id}.md`;
  a.click();
  URL.revokeObjectURL(url);
}

export function buildFixPrompt(f: Finding): string {
  const loc = f.file ? `${f.file}${f.line ? `:${f.line}` : ""}` : "the codebase";
  return [
    `Fix this ${f.severity} issue in ${loc}:`,
    `- Check: ${f.check}`,
    `- Evidence: ${f.evidence}`,
    `- Fix: ${f.fix}`,
    "Keep changes minimal, preserve existing behavior, and run tests to verify.",
  ].join("\n");
}

export function buildCompleteFixPrompt(repoUrl: string, findings: Finding[]): string {
  const missing = findings.filter((f) => f.status === "Missing");
  if (missing.length === 0) return "No missing issues to fix.";
  const items = missing.map((f, i) => {
    const loc = f.file ? `${f.file}${f.line ? `:${f.line}` : ""}` : "repo";
    return `${i + 1}. [${f.severity.toUpperCase()}] ${f.check} (${loc})\n   Evidence: ${f.evidence}\n   Fix: ${f.fix}`;
  });
  return [
    `Fix all ${missing.length} missing issues in ${repoUrl} one by one:`,
    "",
    ...items,
    "",
    "After fixing each item, run the test suite and verify no regressions.",
  ].join("\n");
}

export function buildMarkdownReport(scan: ScanSummary, findings: Finding[]): string {
  const doneCount = findings.filter((f) => f.status === "Done").length;
  const lines = [`# AI Auditor Report — ${scan.repo_url}`, `Done: ${doneCount}/${findings.length} | Status: ${scan.status}`, ""];
  for (const f of findings) {
    const loc = f.file ? ` (${f.file}${f.line ? `:${f.line}` : ""})` : "";
    lines.push(`- **[${f.status}]** \`${f.check}\` (${f.category}, ${f.severity})${loc}: ${f.evidence} — *Fix:* ${f.fix}`);
  }
  return lines.join("\n");
}
