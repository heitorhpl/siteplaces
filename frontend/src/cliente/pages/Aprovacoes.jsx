import React, { useCallback, useEffect, useMemo, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { toast } from "sonner";
import {
  Stamp, Image as ImageIcon, Receipt, Type, Clapperboard, Target, Compass, File,
  Check, Ban, X, Clock3, Loader2, ArrowUpRight,
} from "lucide-react";
import { clientApi } from "../lib/api";
import { useClientAuth } from "../lib/auth";
import { openInline, inlineUrl } from "../lib/files";

const CAT_ICONS = { peca: ImageIcon, orcamento: Receipt, texto: Type, video: Clapperboard, midia: Target, estrategia: Compass, outro: File };

const GROUPINGS = [
  { id: "status", label: "Status" },
  { id: "category", label: "Tipo de material" },
  { id: "campaign", label: "Campanha / projeto" },
  { id: "contract_name", label: "Contrato / ciclo" },
  { id: "product_name", label: "Produto" },
  { id: "month", label: "Mês" },
  { id: "year", label: "Ano" },
];

const STATUS_META = {
  pendente: { label: "Pendente", cls: "bg-accent-yellow/15 text-accent-yellow border-accent-yellow/40", icon: Clock3 },
  aprovado: { label: "Aprovado", cls: "bg-emerald-400/15 text-emerald-400 border-emerald-400/40", icon: Check },
  reprovado: { label: "Reprovado", cls: "bg-rose-400/15 text-rose-400 border-rose-400/40", icon: Ban },
};

const fmtDate = (d) => (d ? new Date(d).toLocaleDateString("pt-BR") : "—");
const monthLabel = (d) => (d ? new Date(`${String(d).slice(0, 10)}T12:00:00`).toLocaleDateString("pt-BR", { month: "long", year: "numeric" }) : "Sem data");

/** Demandar → Aprovações: o cliente aprova peça, orçamento, texto e plano. */
export default function Aprovacoes() {
  const { user } = useClientAuth();
  const [data, setData] = useState(null);
  const [grouping, setGrouping] = useState("status");
  const [filter, setFilter] = useState("");
  const [active, setActive] = useState(null);
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    clientApi.get("/approvals").then(({ data }) => setData(data)).catch(() => setData({ items: [], counts: {} }));
  }, []);
  useEffect(() => { load(); }, [load]);

  const items = useMemo(() => {
    const all = data?.items || [];
    return filter ? all.filter((a) => a.status === filter) : all;
  }, [data, filter]);

  const groups = useMemo(() => {
    const map = new Map();
    for (const a of items) {
      const key = grouping === "month" ? monthLabel(a.ref_date)
        : grouping === "status" ? (STATUS_META[a.status]?.label || a.status)
        : grouping === "category" ? (data.categories.find((c) => c.id === a.category)?.label || a.category)
        : (a[grouping] || "Sem classificação");
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(a);
    }
    return [...map.entries()];
  }, [items, grouping, data]);

  const decide = async (approved) => {
    setBusy(true);
    try {
      await clientApi.post(`/approvals/${active.id}/decide`, { approved, notes });
      toast.success(approved ? `Aprovado por ${user?.name || user?.email}.` : "Reprovado — a Places já foi avisada.");
      window.dispatchEvent(new Event("places:approvals-changed"));
      setActive(null); setNotes(""); load();
    } catch {
      toast.error("Não consegui registrar a decisão.");
    }
    setBusy(false);
  };

  const counts = data?.counts || {};

  return (
    <div className="space-y-6" data-testid="cliente-aprovacoes">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-accent-orange flex items-center gap-1.5">
            <Stamp className="w-3 h-3" /> Demandar
          </div>
          <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight">Aprovações</h1>
          <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-2xl">
            Tudo que depende do seu aval. Qualquer usuário da conta pode aprovar — fica registrado quem decidiu e quando.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {[["", "Tudo", (data?.items || []).length], ["pendente", "Pendentes", counts.pendente || 0], ["aprovado", "Aprovados", counts.aprovado || 0], ["reprovado", "Reprovados", counts.reprovado || 0]].map(([k, label, n]) => (
            <button key={k || "all"} onClick={() => setFilter(k)} data-testid={`aprovacoes-filtro-${k || "todos"}`}
              className={`text-[11px] font-bold px-3.5 py-2 rounded-full border transition-colors ${
                filter === k ? "bg-accent-orange text-black border-accent-orange" : "border-white/15 text-neutral-300 hover:border-white/40"
              }`}>
              {label} <span className="opacity-60">{n}</span>
            </button>
          ))}
        </div>
      </header>

      <div className="flex flex-wrap items-center gap-2 border border-white/10 rounded-xl px-4 py-3 bg-white/[0.02]">
        <span className="text-[10px] uppercase tracking-widest text-neutral-500">Organizar por</span>
        {GROUPINGS.map((g) => (
          <button key={g.id} onClick={() => setGrouping(g.id)} data-testid={`aprovacoes-grupo-${g.id}`}
            className={`text-[11px] px-3 py-1.5 rounded-full border transition-colors ${
              grouping === g.id ? "border-accent-yellow text-accent-yellow bg-accent-yellow/10" : "border-white/10 text-neutral-400 hover:border-white/30"
            }`}>{g.label}</button>
        ))}
      </div>

      {!data && <div className="grid sm:grid-cols-3 gap-4">{[0, 1, 2].map((i) => <div key={i} className="h-48 rounded-2xl bg-white/[0.04] animate-pulse" />)}</div>}

      {data && groups.map(([key, list]) => (
        <section key={key} data-testid={`aprovacoes-secao-${key}`}>
          <div className="flex items-center gap-3 mb-3">
            <span className="text-[11px] uppercase tracking-[0.18em] font-bold text-neutral-300">{key}</span>
            <span className="text-[10px] font-mono text-neutral-600">{list.length}</span>
            <div className="h-px bg-white/8 flex-1" />
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {list.map((a, i) => {
              const Icon = CAT_ICONS[a.category] || File;
              const sm = STATUS_META[a.status] || STATUS_META.pendente;
              const isImg = (a.mime || "").startsWith("image/");
              return (
                <motion.article key={a.id} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.03 }}
                  data-testid={`aprovacao-card-${a.id}`}
                  className="group rounded-2xl border border-white/10 bg-[#131313] overflow-hidden hover:border-white/25 transition-colors flex flex-col">
                  <button onClick={() => { setActive(a); setNotes(""); }} className="block text-left">
                    <div className="h-36 bg-black/50 relative overflow-hidden">
                      {isImg ? (
                        <img src={inlineUrl(`/approvals/${a.id}/file`)} alt={a.title}
                          className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500" />
                      ) : (
                        <div className="w-full h-full grid place-items-center">
                          <Icon className="w-9 h-9 text-neutral-600 group-hover:text-accent-orange transition-colors" />
                        </div>
                      )}
                      <span className={`absolute top-2.5 right-2.5 text-[9px] font-bold uppercase tracking-widest px-2 py-1 rounded-full border backdrop-blur-sm ${sm.cls}`}>
                        {sm.label}
                      </span>
                    </div>
                    <div className="p-4">
                      <div className="text-[9px] uppercase tracking-[0.18em] text-neutral-500">
                        {(data.categories.find((c) => c.id === a.category) || {}).label} · {fmtDate(a.ref_date)}
                      </div>
                      <h3 className="font-display text-base leading-tight text-white mt-1 line-clamp-2">{a.title}</h3>
                      <div className="text-[11px] text-neutral-500 mt-1 truncate">
                        {[a.product_name, a.campaign, a.contract_name].filter(Boolean).join(" · ") || "sem vínculo"}
                      </div>
                      {a.status !== "pendente" && (
                        <div className="text-[11px] text-neutral-400 mt-2 border-t border-white/5 pt-2">
                          <b className={a.status === "aprovado" ? "text-emerald-400" : "text-rose-400"}>
                            {a.status === "aprovado" ? "Aprovado por" : "Reprovado por"} {a.decided_by}
                          </b>{" "}em {fmtDate(a.decided_at)}
                        </div>
                      )}
                    </div>
                  </button>
                  {a.status === "pendente" && (
                    <div className="mt-auto px-4 pb-4">
                      <button onClick={() => { setActive(a); setNotes(""); }} data-testid={`aprovacao-abrir-${a.id}`}
                        className="w-full text-[11px] font-bold border border-accent-orange/50 text-accent-orange hover:bg-accent-orange hover:text-black py-2 rounded-full transition-colors flex items-center justify-center gap-1.5">
                        Analisar e decidir <ArrowUpRight className="w-3 h-3" />
                      </button>
                    </div>
                  )}
                </motion.article>
              );
            })}
          </div>
        </section>
      ))}

      {data && !items.length && (
        <div className="border border-dashed border-white/15 rounded-2xl p-10 text-center" data-testid="aprovacoes-vazio">
          <Stamp className="w-7 h-7 text-neutral-600 mx-auto mb-3" />
          <div className="font-display text-lg">Nada esperando aprovação</div>
          <p className="text-xs text-neutral-400 mt-1.5">Quando a Places enviar peça, orçamento ou plano para aval, aparece aqui.</p>
        </div>
      )}

      <AnimatePresence>
        {active && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            className="fixed inset-0 z-[95] bg-black/85 backdrop-blur-sm flex items-end sm:items-center justify-center sm:p-6"
            onClick={() => setActive(null)} data-testid="aprovacao-modal">
            <motion.div initial={{ y: 40 }} animate={{ y: 0 }} exit={{ y: 40 }} onClick={(e) => e.stopPropagation()}
              className="bg-[#141414] border border-white/10 rounded-t-2xl sm:rounded-2xl w-full max-w-2xl max-h-[92vh] overflow-auto">
              <div className="sticky top-0 bg-[#141414] border-b border-white/10 px-5 py-4 flex items-start justify-between gap-3">
                <div>
                  <div className="text-[10px] uppercase tracking-widest text-accent-orange font-semibold">Aprovação</div>
                  <h3 className="font-display text-xl text-white">{active.title}</h3>
                  <div className="text-[11px] text-neutral-500 mt-0.5">
                    {[active.product_name, active.campaign, active.contract_name].filter(Boolean).join(" · ")}
                  </div>
                </div>
                <button onClick={() => setActive(null)} className="p-2 text-neutral-400 hover:text-white"><X className="w-5 h-5" /></button>
              </div>

              <div className="p-5 space-y-4">
                {(active.mime || "").startsWith("image/") ? (
                  <img src={inlineUrl(`/approvals/${active.id}/file`)} alt={active.title}
                    className="w-full rounded-xl border border-white/10" />
                ) : (
                  <button onClick={() => openInline(`/approvals/${active.id}/file`)} data-testid="aprovacao-abrir-arquivo"
                    className="w-full border border-white/15 rounded-xl py-6 text-sm text-neutral-300 hover:border-accent-orange hover:text-accent-orange transition-colors flex items-center justify-center gap-2">
                    <File className="w-4 h-4" /> Abrir {active.filename}
                  </button>
                )}

                {active.notes && (
                  <div className="text-xs text-neutral-300 bg-white/[0.03] border border-white/10 rounded-xl p-3">
                    <span className="text-[10px] uppercase tracking-widest text-neutral-500 block mb-1">Observação da Places</span>
                    {active.notes}
                  </div>
                )}

                {active.status === "pendente" ? (
                  <>
                    <textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={3}
                      data-testid="aprovacao-comentario"
                      placeholder="Comentário (opcional) — ajustes, ressalvas, o que mudar"
                      className="w-full bg-black/40 border border-white/12 rounded-lg px-3 py-2.5 text-sm" />
                    <div className="flex gap-2">
                      <button onClick={() => decide(false)} disabled={busy} data-testid="aprovacao-reprovar"
                        className="flex-1 border border-rose-400/40 text-rose-400 hover:bg-rose-400/10 font-bold text-sm py-3 rounded-full flex items-center justify-center gap-2">
                        {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Ban className="w-4 h-4" />} Reprovar
                      </button>
                      <button onClick={() => decide(true)} disabled={busy} data-testid="aprovacao-aprovar"
                        className="flex-1 bg-gradient-to-r from-accent-orange to-accent-yellow text-black font-bold text-sm py-3 rounded-full flex items-center justify-center gap-2">
                        {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />} Aprovar
                      </button>
                    </div>
                    <p className="text-[10px] text-neutral-600 text-center">
                      A decisão é registrada em nome de {user?.name || user?.email}.
                    </p>
                  </>
                ) : (
                  <div className="border border-white/10 rounded-xl p-4 text-sm">
                    <b className={active.status === "aprovado" ? "text-emerald-400" : "text-rose-400"}>
                      {active.status === "aprovado" ? "Aprovado" : "Reprovado"} por {active.decided_by}
                    </b>
                    <div className="text-[11px] text-neutral-500 mt-0.5">em {fmtDate(active.decided_at)}</div>
                    {active.decision_notes && <p className="text-xs text-neutral-300 mt-2">“{active.decision_notes}”</p>}
                  </div>
                )}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
