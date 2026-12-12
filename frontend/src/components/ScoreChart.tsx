"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { ScanSummary } from "@/lib/api";
import { Card } from "./ui";

export function ScoreChart({ scans }: { scans: ScanSummary[] }) {
  const completed = scans
    .filter((s) => s.status === "done")
    .slice(0, 10)
    .reverse()
    .map((s) => ({ name: `#${s.id}`, score: s.score }));

  if (completed.length === 0) {
    return null;
  }

  return (
    <Card>
      <h2 className="mb-3 text-sm font-semibold text-slate-200">
        Before vs After Score History
      </h2>
      <div className="h-56 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={completed}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
            <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
            <YAxis domain={[0, 100]} stroke="#94a3b8" fontSize={12} />
            <Tooltip
              contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }}
            />
            <Bar dataKey="score" fill="#6366f1" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}
