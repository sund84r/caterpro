import type { ReactNode } from "react";
import { DIETARY_LABEL } from "./api";

export function Field({ label, children, error }: { label: string; children: ReactNode; error?: string }) {
  return (
    <label className="block text-sm">
      <span className="mb-1.5 block font-medium">{label}</span>
      {children}
      {error ? <span className="mt-1 block text-xs text-red-700">{error}</span> : null}
    </label>
  );
}

export function ErrorNote({ children }: { children: ReactNode }) {
  if (!children) return null;
  return <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{children}</p>;
}

export function DietaryMark({ dietary }: { dietary: string }) {
  return (
    <span className={`mark mark-${dietary}`} title={DIETARY_LABEL[dietary] ?? dietary}>
      <i />
    </span>
  );
}
