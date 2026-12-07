import React from "react";
import { motion } from "framer-motion";
import { Check, Circle } from "lucide-react";

/**
 * FunnelNav — o menu de etapas desenhado como funil: cada etapa é mais
 * estreita que a anterior, na ordem real da conversão. Mostra o volume de
 * registros e sinaliza quais etapas ainda não têm dados.
 */
export default function FunnelNav({ stages, active, onSelect, counts = {} }) {
  const step = 11;
  return (
    <div className="space-y-1.5" data-testid="intel-funnel-nav">
      {stages.map((s, i) => {
        const width = 100 - i * step;
        const isActive = active === s.id;
        const n = counts[s.id] || 0;
        return (
          <div key={s.id} className="flex justify-center">
            <motion.button
              onClick={() => onSelect(s.id)}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.05 }}
              data-testid={`inteligencia-tab-${s.id}`}
              style={{ width: `${width}%` }}
              className={`group relative overflow-hidden rounded-lg border px-4 py-2.5 text-left transition-all duration-300 ${
                isActive
                  ? "border-accent-orange bg-accent-orange/15"
                  : n
                    ? "border-white/12 bg-white/[0.03] hover:border-white/35"
                    : "border-dashed border-white/10 bg-transparent hover:border-white/25"
              }`}>
              <div className="flex items-center gap-2.5">
                <s.Icon className={`w-4 h-4 shrink-0 ${isActive ? "text-accent-orange" : n ? "text-neutral-300" : "text-neutral-600"}`} />
                <span className={`text-xs font-semibold truncate ${isActive ? "text-white" : n ? "text-neutral-200" : "text-neutral-500"}`}>
                  {s.label}
                </span>
                <span className="ml-auto flex items-center gap-2 shrink-0">
                  {n ? (
                    <>
                      <span className="text-[11px] font-mono text-accent-yellow">{n.toLocaleString("pt-BR")}</span>
                      <Check className="w-3 h-3 text-emerald-400" />
                    </>
                  ) : (
                    <>
                      <span className="text-[10px] uppercase tracking-widest text-neutral-600 hidden sm:inline">sem dados</span>
                      <Circle className="w-3 h-3 text-neutral-700" />
                    </>
                  )}
                </span>
              </div>
            </motion.button>
          </div>
        );
      })}
    </div>
  );
}

/** Bloco "usamos esta categoria para aferir sobre isso, isso e aquilo". */
export function PurposeCard({ purpose, label }) {
  if (!purpose) return null;
  return (
    <section className="border border-white/10 rounded-2xl bg-gradient-to-br from-accent-orange/[0.07] to-transparent p-5" data-testid="intel-purpose">
      <div className="text-[10px] uppercase tracking-widest font-bold text-accent-orange">{purpose.role}</div>
      <h2 className="font-display text-lg sm:text-xl text-white tracking-tight mt-1">{label}</h2>
      <p className="text-xs text-neutral-300 mt-1.5 max-w-3xl leading-relaxed">{purpose.what}</p>
      <div className="mt-3">
        <div className="text-[10px] uppercase tracking-widest font-semibold text-neutral-400 mb-1.5">Usamos esta etapa para aferir</div>
        <ul className="grid sm:grid-cols-2 gap-x-6 gap-y-1">
          {(purpose.measures || []).map((m, i) => (
            <li key={i} className="text-xs text-neutral-300 flex gap-2 leading-relaxed">
              <span className="text-accent-yellow shrink-0">→</span> {m}
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
