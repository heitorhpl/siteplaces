import React, { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { FileSignature, ChevronDown, Barcode, ReceiptText, FileText, CalendarClock, Building2, Layers } from "lucide-react";
import { clientApi } from "../lib/api";
import { openInline } from "../lib/files";

const STATUS_CLS = {
  "Pago": "text-emerald-400 border-emerald-400/40 bg-emerald-400/10",
  "Em aberto": "text-accent-yellow border-accent-yellow/40 bg-accent-yellow/10",
  "Vencido": "text-rose-400 border-rose-400/40 bg-rose-400/10",
  "Cancelado": "text-neutral-500 border-white/15 bg-white/5",
};

const fmtDate = (d) => (d ? new Date(`${String(d).slice(0, 10)}T12:00:00`).toLocaleDateString("pt-BR") : "—");

/** Financeiro → Contratos: cada contrato é uma caixa com seus boletos e notas. */
export default function ContractsBoard({ productId = "" }) {
  const [contracts, setContracts] = useState(null);
  const [open, setOpen] = useState({});

  useEffect(() => {
    clientApi.get("/contracts", { params: productId ? { product_id: productId } : {} }).then(({ data }) => {
      setContracts(data.contracts || []);
      if (data.contracts?.length) setOpen({ [data.contracts[0].id]: true });
    }).catch(() => setContracts([]));
  }, [productId]);

  if (!contracts) return <div className="h-32 rounded-2xl bg-white/[0.04] animate-pulse" />;

  return (
    <section data-testid="financeiro-contratos" className="space-y-3">
      <div className="flex items-center gap-3">
        <FileSignature className="w-4 h-4 text-accent-orange" />
        <div>
          <div className="text-xs uppercase tracking-[0.18em] text-accent-orange font-bold">Contratos</div>
          <div className="text-[11px] text-neutral-500">
            Um contrato por produto (ou institucional), com seus ciclos de renovação, boletos e notas fiscais.
          </div>
        </div>
      </div>

      {contracts.map((c, i) => {
        const isOpen = !!open[c.id];
        const life = c.life || {};
        return (
          <motion.div key={c.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }}
            data-testid={`contrato-box-${c.id}`}
            className="rounded-2xl border border-white/10 bg-[#131313] overflow-hidden">
            <button onClick={() => setOpen((s) => ({ ...s, [c.id]: !s[c.id] }))}
              data-testid={`contrato-toggle-${c.id}`}
              className="w-full text-left px-5 py-4 flex flex-wrap items-center gap-3 hover:bg-white/[0.02] transition-colors">
              <div className="w-10 h-10 rounded-xl bg-accent-orange/10 border border-accent-orange/30 grid place-items-center shrink-0">
                <FileSignature className="w-5 h-5 text-accent-orange" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <h3 className="font-display text-lg text-white tracking-tight">{c.product_name}</h3>
                  <span className="text-[9px] font-bold uppercase tracking-widest px-2 py-0.5 rounded-full bg-white/10 text-neutral-300">{c.cycle}</span>
                  {c.is_institutional && (
                    <span className="text-[9px] font-bold uppercase tracking-widest px-2 py-0.5 rounded-full border border-accent-yellow/40 text-accent-yellow">institucional</span>
                  )}
                  <span className={`text-[9px] font-bold uppercase tracking-widest px-2 py-0.5 rounded-full border ${
                    c.status === "Ativo" ? "border-emerald-400/40 text-emerald-400 bg-emerald-400/10" : "border-white/15 text-neutral-400"
                  }`}>{c.status}</span>
                </div>
                <div className="flex flex-wrap gap-1.5 mt-1">
                  {c.is_umbrella ? (
                    <span className="text-[9px] uppercase tracking-widest px-2 py-0.5 rounded-full bg-white/8 text-neutral-300 flex items-center gap-1">
                      <Layers className="w-2.5 h-2.5" /> cobre todos os produtos
                    </span>
                  ) : c.products.map((p) => (
                    <span key={p.id} className="text-[9px] uppercase tracking-widest px-2 py-0.5 rounded-full border border-white/12 text-neutral-300 flex items-center gap-1">
                      <Building2 className="w-2.5 h-2.5" /> {p.name}
                    </span>
                  ))}
                </div>
                <div className="text-[11px] text-neutral-500 mt-1">
                  {c.number && <span className="font-mono">{c.number} · </span>}
                  {fmtDate(c.start_date)} → {fmtDate(c.end_date)}
                  {c.monthly_value && <span> · {c.monthly_value}/mês</span>}
                  {c.scope && <span> · {c.scope}</span>}
                </div>
                {life.pct != null && (
                  <div className="flex items-center gap-2 mt-2 max-w-md">
                    <div className="h-1.5 rounded-full bg-white/8 flex-1 overflow-hidden">
                      <motion.div initial={{ width: 0 }} animate={{ width: `${life.pct}%` }} transition={{ duration: 0.8 }}
                        className={`h-full ${life.phase === "reta_final" ? "bg-gradient-to-r from-accent-yellow to-rose-400" : "bg-gradient-to-r from-accent-orange to-accent-yellow"}`} />
                    </div>
                    <span className="text-[10px] font-mono text-neutral-500">{life.pct}%</span>
                  </div>
                )}
              </div>
              <div className="flex items-center gap-3 shrink-0">
                <span className="text-[10px] text-neutral-500">{c.boletos.length} boletos · {c.notas.length} notas</span>
                <ChevronDown className={`w-4 h-4 text-neutral-500 transition-transform ${isOpen ? "rotate-180" : ""}`} />
              </div>
            </button>

            <AnimatePresence initial={false}>
              {isOpen && (
                <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }}
                  transition={{ duration: 0.25 }} className="overflow-hidden">
                  <div className="px-5 pb-5 grid md:grid-cols-2 gap-5 border-t border-white/5 pt-4">
                    <DocColumn title="Boletos" icon={Barcode} items={c.boletos} testid={`contrato-boletos-${c.id}`} />
                    <DocColumn title="Notas Fiscais" icon={ReceiptText} items={c.notas} testid={`contrato-notas-${c.id}`} />
                  </div>
                  {c.filename && (
                    <div className="px-5 pb-5">
                      <button onClick={() => openInline(`/contracts/file/${c.id}`)} data-testid={`contrato-pdf-${c.id}`}
                        className="text-[11px] font-bold border border-white/15 text-neutral-300 hover:border-accent-orange hover:text-accent-orange px-4 py-2 rounded-full flex items-center gap-1.5 transition-colors">
                        <FileText className="w-3 h-3" /> Abrir contrato assinado
                      </button>
                    </div>
                  )}
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
        );
      })}

      {!contracts.length && (
        <div className="border border-dashed border-white/15 rounded-2xl p-8 text-center" data-testid="contratos-vazio">
          <FileSignature className="w-6 h-6 text-neutral-600 mx-auto mb-2" />
          <div className="font-display text-base">Nenhum contrato cadastrado ainda</div>
          <p className="text-xs text-neutral-400 mt-1">Assim que a Places subir o contrato, os boletos e as notas aparecem aqui.</p>
        </div>
      )}
    </section>
  );
}

function DocColumn({ title, icon: Icon, items, testid }) {
  return (
    <div data-testid={testid}>
      <div className="flex items-center gap-2 mb-2">
        <Icon className="w-3.5 h-3.5 text-accent-yellow" />
        <span className="text-[10px] uppercase tracking-widest font-bold text-neutral-400">{title}</span>
        <span className="text-[10px] font-mono text-neutral-600">{items.length}</span>
      </div>
      <div className="space-y-1.5">
        {items.map((d) => (
          <button key={d.id} onClick={() => openInline(`/contracts/file/${d.id}`)} data-testid={`doc-${d.id}`}
            className="w-full text-left flex items-center gap-2.5 px-3 py-2 rounded-lg border border-white/8 hover:border-accent-orange/50 hover:bg-white/[0.03] transition-colors group">
            <FileText className="w-3.5 h-3.5 text-neutral-500 group-hover:text-accent-orange shrink-0" />
            <div className="min-w-0 flex-1">
              <div className="text-xs text-white truncate">{d.competence || d.filename}</div>
              <div className="text-[10px] text-neutral-500 flex items-center gap-1">
                {d.due_date && <><CalendarClock className="w-2.5 h-2.5" /> vence {fmtDate(d.due_date)}</>}
                {d.amount && <span>· {d.amount}</span>}
              </div>
            </div>
            {d.status && (
              <span className={`text-[9px] font-bold uppercase tracking-widest px-2 py-0.5 rounded-full border shrink-0 ${STATUS_CLS[d.status] || "border-white/15 text-neutral-400"}`}>
                {d.status}
              </span>
            )}
          </button>
        ))}
        {!items.length && <div className="text-[11px] text-neutral-600 border border-dashed border-white/10 rounded-lg py-4 text-center">nada por aqui</div>}
      </div>
    </div>
  );
}
