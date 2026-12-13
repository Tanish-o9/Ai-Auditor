import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import type { ButtonHTMLAttributes, InputHTMLAttributes } from "react";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function Button({ children, className, ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center rounded-[6px] bg-cobalt px-4 py-2 text-sm font-medium text-white transition-opacity hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-cobalt focus:ring-offset-1 disabled:opacity-50",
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
        "w-full rounded-[6px] border border-line bg-white px-3 py-2 text-sm text-ink placeholder:text-slateMuted focus:border-cobalt focus:outline-none",
        className
      )}
      {...props}
    />
  );
}

export function statusClass(status: string): string {
  if (status === "Done") return "bg-done";
  if (status === "Missing") return "bg-missing";
  if (status === "Unverified") return "stripe-amber";
  return "border border-dashed border-line bg-white";
}

export function StatusSwatch({ status, size = "sm" }: { status: string; size?: "sm" | "md" }) {
  const dim = size === "md" ? "h-5 w-4" : "h-3 w-3";
  return <span aria-hidden="true" className={cn("inline-block shrink-0", dim, statusClass(status))} />;
}
