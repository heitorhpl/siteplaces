import React from "react";
import { motion } from "framer-motion";
import { fmt } from "./format";

const STAGE_COLORS = ["#FF5E00", "#D4FF00", "#10B981", "#06B6D4", "#A855F7"];

/**
 * Funil leads → visitas → conversões. Barras proporcionais com taxa de
 * passagem entre etapas; clicar numa etapa a destaca.
 */
export default function FunnelChart({ stages = [], onSelect, selected }) {
  if (!stages.length) return null;
  const max = Math.max(...stages.map((s) => s.value || 0), 1);

  return (
    <section className="border border-white/10 rounded-2xl bg-[#141414] p-5" data-testid="intel-funnel">
      <div className="mb-4">
        <div className="text-[10px] uppercase tracking-widest font-semibold text-accent-orange">Funil comercial</div>
        <h3 className="font-display text-lg sm:text-xl text-white tracking-tight">
          {stages.map((s) => s.stage).join(" → ")}
        </h3>
        <p className="text-[11px] text-neutral-500 mt-0.5">
          Cada etapa mostra o volume absoluto e o percentual sobre a etapa anterior — é aí que aparece onde o funil vaza.
          Clique numa etapa para destacar.
        </p>
      </div>
      <div className="space-y-3">
        {stages.map((s, i) => {
          const width = Math.max(6, Math.round(100 * (s.value || 0) / max));
          const prev = stages[i - 1];
          const step = prev && prev.value ? (100 * (s.value || 0) / prev.value) : null;
          const active = selected === s.stage;
          return (
            <motion.button key={s.stage} onClick={() => onSelect?.(active ? null : s.stage)}
              initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.08 }}
              data-testid={`intel-funnel-stage-${i}`}
              className={`w-full text-left group ${active ? "" : "opacity-95 hover:opacity-100"}`}>
              <div className="flex items-baseline justify-between mb-1">
                <span className="text-xs font-semibold text-white">{s.stage}</span>
                <span className="text-[11px] font-mono text-neutral-400">
                  {fmt(s.value, "int")}
                  {step !== null && <span className="ml-2 text-accent-yellow">{step.toFixed(1)}% da etapa anterior</span>}
                </span>
              </div>
              <div className="h-8 rounded-lg bg-white/[0.04] overflow-hidden relative">
                <motion.div initial={{ width: 0 }} animate={{ width: `${width}%` }} transition={{ duration: 0.7, delay: i * 0.08 }}
                  className="h-full rounded-lg flex items-center px-3"
                  style={{ background: `linear-gradient(90deg, ${STAGE_COLORS[i % STAGE_COLORS.length]}, ${STAGE_COLORS[i % STAGE_COLORS.length]}55)`, outline: active ? "2px solid #fff" : "none" }}>
                  <span className="text-[11px] font-bold text-black/80">{s.rate}%</span>
                </motion.div>
              </div>
            </motion.button>
          );
        })}
      </div>
    </section>
  );
}
