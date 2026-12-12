import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from "react";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function Card({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cn("rounded-xl border border-slate-800 bg-slate-900 p-5 shadow", className)}>
      {children}
    </div>
  );
}

export function Button({
  children,
  className,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-indigo-500 disabled:opacity-50",
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}

export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-indigo-500 focus:outline-none",
        className
      )}
      {...props}
    />
  );
}

const STATUS_STYLE: Record<string, string> = {
  Done: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  Missing: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  Unverified: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  "Not checked": "bg-slate-500/15 text-slate-300 border-slate-500/30",
};

export function Badge({ status }: { status: string }) {
  const style = STATUS_STYLE[status] ?? STATUS_STYLE["Not checked"];
  return (
    <span className={cn("rounded-full border px-2.5 py-0.5 text-xs font-medium", style)}>
      {status}
    </span>
  );
}
