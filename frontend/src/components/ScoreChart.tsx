"use client";

import { RotateCw, Trash2 } from "lucide-react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { ScanSummary } from "@/lib/api";

export function ScoreChart({
  scans,
  onSelect,
  onRescan,
  onDelete,
}: {
  scans: ScanSummary[];
  onSelect: (scan: ScanSummary) => void;
  onRescan: (repoUrl: string) => void;
  onDelete: (scanId: number) => void;
}) {
  const completed = scans.filter((s) => s.status === "done");
  const chartData = completed.slice(0, 10).reverse().map((s) => ({ name: `#${s.id}`, done: s.done_count }));

  if (scans.length === 0) {
    return (
      <div className="border border-line bg-mist p-6 text-sm text-slateMuted">
        No scans yet. Paste a GitHub repo link to run your first inspection.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {chartData.length > 1 && (
        <div className="border border-line bg-white p-5">
          <h2 className="mb-3 text-sm font-semibold text-ink">Done Items Across Scans</h2>
          <div className="h-48 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid stroke="#D9DEE7" strokeDasharray="3 3" />
                <XAxis dataKey="name" stroke="#566175" fontSize={12} />
                <YAxis allowDecimals={false} stroke="#566175" fontSize={12} />
                <Tooltip contentStyle={{ backgroundColor: "#FFFFFF", borderColor: "#D9DEE7", color: "#17202E" }} />
                <Line type="monotone" dataKey="done" stroke="#2448C9" strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <div className="overflow-x-auto border border-line bg-white">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-line bg-mist text-xs text-slateMuted">
            <tr>
              <th className="px-4 py-2.5 font-medium">Repo</th>
              <th className="px-4 py-2.5 font-medium">Date</th>
              <th className="px-4 py-2.5 font-medium">Done / Total</th>
              <th className="px-4 py-2.5 font-medium">Status</th>
              <th className="px-4 py-2.5 font-medium text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {scans.map((s) => (
              <tr key={s.id} onClick={() => onSelect(s)} className="cursor-pointer hover:bg-mist">
                <td className="px-4 py-2.5 font-mono text-xs text-cobalt">#{s.id} {s.repo_url.replace("https://github.com/", "")}</td>
                <td className="px-4 py-2.5 text-xs text-slateMuted">{new Date(s.created_at).toLocaleDateString()}</td>
                <td className="px-4 py-2.5 font-mono text-xs text-ink">{s.status === "done" ? `${s.done_count} / ${s.total_count}` : "—"}</td>
                <td className="px-4 py-2.5 text-xs text-slateMuted">{s.status}</td>
                <td className="px-4 py-2.5 text-right" onClick={(e) => e.stopPropagation()}>
                  <button type="button" onClick={() => onRescan(s.repo_url)} title="Re-scan" className="mr-2 text-slateMuted hover:text-cobalt">
                    <RotateCw className="inline h-3.5 w-3.5" />
                  </button>
                  <button type="button" onClick={() => onDelete(s.id)} title="Delete scan" className="text-slateMuted hover:text-missing">
                    <Trash2 className="inline h-3.5 w-3.5" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
