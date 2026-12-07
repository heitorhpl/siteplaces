import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { ChevronRight, MapPin, CornerDownLeft } from "lucide-react";

/**
 * Cascata geográfica: estado → cidade → bairro. Cada nível é uma barra
 * proporcional com volume e percentual dentro do nível acima; o clique desce.
 */
export default function CascadeChart({ chart }) {
  const [path, setPath] = useState([]);

  let nodes = chart.data || [];
  for (const step of path) {
    nodes = (nodes.find((n) => n.name === step)?.children) || [];
  }
  const levelLabel = chart.levels?.[path.length] || "Nível";
  const max = Math.max(...nodes.map((n) => n.value || 0), 1);

  return (
    <div data-testid={`cascade-${chart.id}`}>
      <div className="flex flex-wrap items-center gap-1.5 mb-3 text-[11px]">
        <button onClick={() => setPath([])}
          className={`uppercase tracking-widest font-semibold ${path.length ? "text-neutral-400 hover:text-accent-orange" : "text-accent-orange"}`}>
          {chart.levels?.[0] || "Tudo"}
        </button>
        {path.map((step, i) => (
          <span key={step} className="flex items-center gap-1.5">
            <ChevronRight className="w-3 h-3 text-neutral-600" />
            <button onClick={() => setPath(path.slice(0, i + 1))} data-testid={`cascade-crumb-${i}`}
              className={`font-semibold ${i === path.length - 1 ? "text-white" : "text-neutral-400 hover:text-accent-orange"}`}>
              {step}
            </button>
          </span>
        ))}
        <span className="ml-auto text-[10px] uppercase tracking-widest text-neutral-600">
          {nodes.length} {levelLabel.toLowerCase()}
        </span>
      </div>

      <div className="space-y-1.5 max-h-[300px] overflow-y-auto pr-1">
        <AnimatePresence initial={false} mode="popLayout">
          {nodes.map((n, i) => {
            const openable = (n.children || []).length > 0;
            return (
              <motion.button key={`${path.join(">")}-${n.name}`} layout
                initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0 }}
                transition={{ delay: Math.min(i * 0.02, 0.3) }}
                onClick={() => openable && setPath([...path, n.name])}
                data-testid={`cascade-node-${n.name}`}
                className={`relative w-full text-left rounded-lg overflow-hidden group ${openable ? "cursor-pointer" : "cursor-default"}`}>
                <div className="absolute inset-y-0 left-0 bg-accent-orange/20 group-hover:bg-accent-orange/35 transition-colors"
                  style={{ width: `${Math.max(6, (n.value / max) * 100)}%` }} />
                <div className="relative flex items-center gap-2 px-3 py-2">
                  <MapPin className="w-3 h-3 text-accent-orange/70 shrink-0" />
                  <span className="text-xs text-white truncate flex-1">{n.name}</span>
                  <span className="text-xs font-mono text-accent-yellow shrink-0">{n.value.toLocaleString("pt-BR")}</span>
                  <span className="text-[10px] font-mono text-neutral-400 shrink-0 w-12 text-right">
                    {String(n.pct ?? "").replace(".", ",")}%
                  </span>
                  {openable && <ChevronRight className="w-3.5 h-3.5 text-neutral-500 group-hover:text-accent-orange shrink-0" />}
                </div>
              </motion.button>
            );
          })}
        </AnimatePresence>
        {!nodes.length && (
          <div className="text-xs text-neutral-500 py-6 text-center">Sem detalhamento neste nível.</div>
        )}
      </div>

      {path.length > 0 && (
        <button onClick={() => setPath(path.slice(0, -1))} data-testid="cascade-back"
          className="mt-2 text-[10px] uppercase tracking-widest text-accent-yellow flex items-center gap-1.5">
          <CornerDownLeft className="w-3 h-3" /> voltar um nível
        </button>
      )}
    </div>
  );
}
