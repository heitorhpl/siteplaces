import React from "react";

/** Formatação numérica BR compartilhada pelos cards, gráficos e PDF. */
export function fmt(value, format) {
  const n = Number(value ?? 0);
  if (format === "currency") {
    if (Math.abs(n) >= 1_000_000) return `R$ ${(n / 1_000_000).toLocaleString("pt-BR", { maximumFractionDigits: 2 })} mi`;
    if (Math.abs(n) >= 1_000) return `R$ ${(n / 1_000).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} mil`;
    return `R$ ${n.toLocaleString("pt-BR", { maximumFractionDigits: 2 })}`;
  }
  if (format === "percent") return `${n.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;
  if (format === "decimal") return n.toLocaleString("pt-BR", { maximumFractionDigits: 1 });
  return n.toLocaleString("pt-BR", { maximumFractionDigits: 0 });
}

export function fmtFull(value, format) {
  const n = Number(value ?? 0);
  if (format === "currency") return n.toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 2 });
  return fmt(n, format);
}

export const TONES = {
  orange: { text: "text-accent-orange", bg: "bg-accent-orange/10", border: "border-accent-orange/40", hex: "#FF5E00" },
  yellow: { text: "text-accent-yellow", bg: "bg-accent-yellow/10", border: "border-accent-yellow/40", hex: "#D4FF00" },
  emerald: { text: "text-emerald-400", bg: "bg-emerald-400/10", border: "border-emerald-400/40", hex: "#10B981" },
  cyan: { text: "text-cyan-400", bg: "bg-cyan-400/10", border: "border-cyan-400/40", hex: "#06B6D4" },
  rose: { text: "text-rose-400", bg: "bg-rose-400/10", border: "border-rose-400/40", hex: "#F43F5E" },
  purple: { text: "text-purple-400", bg: "bg-purple-400/10", border: "border-purple-400/40", hex: "#A855F7" },
};

export const CHART_COLORS = ["#FF5E00", "#D4FF00", "#10B981", "#06B6D4", "#A855F7", "#F43F5E", "#F59E0B", "#3B82F6", "#EC4899", "#14B8A6", "#8B5CF6", "#84CC16", "#64748B"];

export function Skeleton({ className = "" }) {
  return <div className={`animate-pulse rounded-xl bg-white/[0.04] ${className}`} />;
}
