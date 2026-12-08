import React, { useCallback, useEffect, useState } from "react";
import { motion } from "framer-motion";
import { toast } from "sonner";
import {
  Lightbulb, Database, Target, UserCheck, Send, RefreshCw, Loader2, ChevronRight, Sparkles,
} from "lucide-react";
import { clientApi } from "../lib/api";

const PRIO = {
  alta: "border-rose-500/50 text-rose-300 bg-rose-500/5",
  média: "border-accent-yellow/50 text-accent-yellow bg-accent-yellow/5",
  baixa: "border-white/15 text-neutral-400",
};
const FLOW = ["nova", "em análise", "aprovada", "em execução", "concluída", "descartada"];

/** Próximos movimentos: recomendação com evidência, dono, prioridade e status. */
export default function Movimentos() {
  const [data, setData] = useState(null);
  const [filter, setFilter] = useState("abertas");
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    clientApi.get("/recommendations").then(({ data }) => setData(data)).catch(() => setData({ items: [] }));
  }, []);
  useEffect(() => { load(); }, [load]);

  const refresh = async () => {
    setBusy(true);
    try {
      const { data: r } = await clientApi.post("/recommendations/refresh", {});
      toast.success(r.novos ? `${r.novos} novo(s) movimento(s) identificado(s).` : "Nenhum movimento novo com os dados atuais.");
      load();
    } catch {
      toast.error("Não consegui rodar a análise agora.");
    }
    setBusy(false);
  };

  const setStatus = async (id, status) => {
    await clientApi.post(`/recommendations/${id}/status`, { status });
    toast.success(`Movimento marcado como ${status}.`);
    load();
  };

  const toDemand = async (id) => {
    try {
      const { data: r } = await clientApi.post(`/recommendations/${id}/to-demand`, {});
      toast.success("Virou demanda para a agência.", { description: `Protocolo ${r.demand_id}` });
      load();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Não consegui criar a demanda.");
    }
  };

  const items = (data?.items || []).filter((m) =>
    filter === "todas" ? true : filter === "abertas" ? !["concluída", "descartada"].includes(m.status) : m.status === filter);

  return (
    <div className="space-y-6" data-testid="cliente-movimentos">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-accent-orange flex items-center gap-1.5">
            <Lightbulb className="w-3 h-3" /> Decisão com lastro
          </div>
          <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight">Próximos movimentos</h1>
          <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl">
            Cada recomendação mostra o que foi identificado, os dados que sustentam, a ação proposta, o responsável e a
            prioridade. Aprovou, vira demanda para a agência em um clique.
          </p>
        </div>
        <button onClick={refresh} disabled={busy} data-testid="movimentos-atualizar"
          className="text-[11px] font-bold border border-white/15 hover:border-accent-orange text-neutral-200 px-5 py-2.5 rounded-full flex items-center gap-1.5 transition-colors">
          {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />} Reanalisar dados
        </button>
      </header>

      <div className="flex flex-wrap gap-1.5" data-testid="movimentos-filtros">
        {["abertas", "todas", ...FLOW].map((f) => (
          <button key={f} onClick={() => setFilter(f)} data-testid={`movimentos-filtro-${f.replace(/\s/g, "-")}`}
            className={`text-[10px] uppercase tracking-widest px-3 py-1.5 rounded-full border transition-colors ${
              filter === f ? "bg-accent-orange text-black border-accent-orange font-bold" : "border-white/12 text-neutral-400 hover:border-white/30"}`}>
            {f}
          </button>
        ))}
      </div>

      {!data && <div className="space-y-3">{[0, 1].map((i) => <div key={i} className="h-40 rounded-2xl bg-white/[0.04] animate-pulse" />)}</div>}

      {data && !items.length && (
        <div className="rounded-3xl border border-dashed border-white/15 p-8 text-center" data-testid="movimentos-vazio">
          <Sparkles className="w-8 h-8 mx-auto text-neutral-700" />
          <div className="font-display text-lg mt-2">Nenhum movimento neste filtro</div>
          <p className="text-xs text-neutral-500 mt-1">A análise roda toda semana e sempre que novos dados entram na base.</p>
        </div>
      )}

      <div className="space-y-3">
        {items.map((m, i) => (
          <motion.article key={m.id} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }}
            data-testid={`movimento-${m.id}`}
            className="rounded-2xl border border-white/10 bg-[#121212] p-5 hover:border-white/20 transition-colors">
            <div className="flex flex-wrap items-center gap-2 mb-2">
              <span className={`text-[9px] uppercase tracking-widest px-2.5 py-1 rounded-full border ${PRIO[m.priority] || PRIO.baixa}`}>
                prioridade {m.priority}
              </span>
              <span className="text-[9px] uppercase tracking-widest px-2.5 py-1 rounded-full border border-white/12 text-neutral-400">
                {data.origins?.[m.origin] || m.origin}
              </span>
              <span className="text-[9px] uppercase tracking-widest px-2.5 py-1 rounded-full bg-white/5 text-neutral-300">
                {m.status}
              </span>
              {m.demand_id && (
                <span className="text-[9px] uppercase tracking-widest px-2.5 py-1 rounded-full border border-emerald-500/40 text-emerald-300">
                  virou demanda
                </span>
              )}
            </div>

            <h2 className="font-display text-lg sm:text-xl text-white leading-snug">{m.title}</h2>
            {m.finding && <p className="text-xs text-neutral-300 mt-2 leading-relaxed">{m.finding}</p>}

            <div className="grid sm:grid-cols-2 gap-3 mt-3">
              {(m.evidence || []).length > 0 && (
                <div className="border border-white/8 rounded-xl p-3">
                  <div className="text-[9px] uppercase tracking-[0.16em] text-neutral-500 flex items-center gap-1 mb-1.5">
                    <Database className="w-3 h-3" /> Dados que sustentam
                  </div>
                  <ul className="space-y-1">
                    {m.evidence.map((e, k) => <li key={k} className="text-[11px] text-neutral-400 leading-snug">• {e}</li>)}
                  </ul>
                </div>
              )}
              <div className="border border-white/8 rounded-xl p-3 space-y-2">
                {m.opportunity && (
                  <div>
                    <div className="text-[9px] uppercase tracking-[0.16em] text-neutral-500 flex items-center gap-1"><Target className="w-3 h-3" /> Oportunidade</div>
                    <div className="text-[11px] text-neutral-400 leading-snug">{m.opportunity}</div>
                  </div>
                )}
                {m.action && (
                  <div>
                    <div className="text-[9px] uppercase tracking-[0.16em] text-neutral-500 flex items-center gap-1"><ChevronRight className="w-3 h-3" /> Ação proposta</div>
                    <div className="text-[11px] text-neutral-300 leading-snug">{m.action}</div>
                  </div>
                )}
                <div className="text-[10px] text-neutral-500 flex items-center gap-1 pt-1">
                  <UserCheck className="w-3 h-3" /> Responsável sugerido: <span className="text-neutral-300">{m.owner}</span>
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-1.5 mt-3 pt-3 border-t border-white/5">
              {["em análise", "aprovada", "descartada", "concluída"].filter((s) => s !== m.status).map((s) => (
                <button key={s} onClick={() => setStatus(m.id, s)} data-testid={`movimento-${m.id}-status-${s.replace(/\s/g, "-")}`}
                  className="text-[10px] uppercase tracking-widest border border-white/12 hover:border-accent-orange text-neutral-300 px-3 py-1.5 rounded-full transition-colors">
                  marcar {s}
                </button>
              ))}
              {!m.demand_id && (
                <button onClick={() => toDemand(m.id)} data-testid={`movimento-${m.id}-demanda`}
                  className="text-[10px] uppercase tracking-widest font-bold bg-gradient-to-r from-accent-orange to-accent-yellow text-black px-4 py-1.5 rounded-full flex items-center gap-1.5">
                  <Send className="w-3 h-3" /> virar demanda
                </button>
              )}
            </div>
          </motion.article>
        ))}
      </div>
    </div>
  );
}
