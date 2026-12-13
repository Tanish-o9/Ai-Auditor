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

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function request<T>(path: string, token?: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = { ...(init?.headers as Record<string, string>) };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const res = await fetch(`${API_URL}${path}`, { ...init, headers });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const checkHealth = () => request<{ status: string }>("/health");
export const listScans = (token: string) => request<ScanSummary[]>("/scans", token);
export const getScan = (id: number, token: string) => request<ScanSummary>(`/scans/${id}`, token);
export const getReport = (id: number, token: string) => request<Finding[]>(`/scans/${id}/report`, token);

export const submitScan = (repoUrl: string, token: string) =>
  request<{ scan_id: number; status: string }>("/scans", token, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ repo_url: repoUrl }),
  });

export function buildFixPrompt(f: Finding): string {
  const loc = f.file ? `${f.file}${f.line ? `:${f.line}` : ""}` : "the codebase";
  return `Fix '${f.check}' (${f.severity}) in ${loc}.\nEvidence: ${f.evidence}\nGuidance: ${f.fix}`;
}

export function buildMarkdownReport(scan: ScanSummary, findings: Finding[]): string {
  const doneCount = findings.filter((f) => f.status === "Done").length;
  const lines = [
    `# AI Auditor Report — ${scan.repo_url}`,
    `Done: ${doneCount}/${findings.length} | Status: ${scan.status}`,
    "",
  ];
  for (const f of findings) {
    const loc = f.file ? ` (${f.file}${f.line ? `:${f.line}` : ""})` : "";
    lines.push(`- **[${f.status}]** \`${f.check}\` (${f.category}, ${f.severity})${loc}: ${f.evidence} — *Fix:* ${f.fix}`);
  }
  return lines.join("\n");
}
