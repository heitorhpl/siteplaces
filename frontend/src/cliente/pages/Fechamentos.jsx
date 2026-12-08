import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  FileBarChart, Download, TrendingUp, TrendingDown, Minus, ChevronLeft, Package,
  AlertTriangle, CheckCircle2, Lightbulb, Globe2, Info,
} from "lucide-react";
import { clientApi, CLIENT_API_BASE } from "../lib/api";

const fmtBRL = (n) => new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 }).format(n || 0);
const fmtNum = (n) => new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 }).format(n || 0);
const show = (v, unit) => (unit === "BRL" ? fmtBRL(v) : unit === "%" ? `${fmtNum(v)}%` : unit === "x" ? `${fmtNum(v)}×` : fmtNum(v));

const BLOCKS = [
  { key: "destaques", label: "Destaques do período", icon: CheckCircle2, tone: "text-emerald-400" },
  { key: "gargalos", label: "Gargalos identificados", icon: AlertTriangle, tone: "text-accent-yellow" },
  { key: "recomendacoes", label: "Recomendações para o próximo mês", icon: Lightbulb, tone: "text-accent-orange" },
  { key: "mercado", label: "Mercado e pesquisas", icon: Globe2, tone: "text-sky-400" },
];

/** Fechamento mensal: histórico permanente + leitura executiva + PDF. */
export default function Fechamentos() {
  const [items, setItems] = useState(null);
  const [open, setOpen] = useState(null);

  useEffect(() => { clientApi.get("/reports").then(({ data }) => setItems(data.items || [])); }, []);

  const load = async (id) => {
    const { data } = await clientApi.get(`/reports/${id}`);
    setOpen(data);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  if (open) {
    const n = open.narrative || {};
    return (
      <div className="space-y-6" data-testid="cliente-fechamento-detalhe">
        <button onClick={() => setOpen(null)} data-testid="fechamento-voltar"
          className="text-[11px] uppercase tracking-widest text-neutral-400 hover:text-accent-orange flex items-center gap-1">
          <ChevronLeft className="w-3.5 h-3.5" /> todos os fechamentos
        </button>

        <header className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-accent-orange flex items-center gap-1.5">
              <FileBarChart className="w-3 h-3" /> Fechamento mensal
            </div>
            <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight capitalize">{open.period_label}</h1>
            <p className="text-xs text-neutral-500 mt-1">
              {open.product_name || "Toda a carteira"} · publicado em {new Date(open.published_at).toLocaleDateString("pt-BR")}
              {open.ai ? " · leitura analítica gerada sobre os dados da conta" : ""}
            </p>
          </div>
          <a href={`${CLIENT_API_BASE}/reports/${open.id}/pdf`} target="_blank" rel="noreferrer" data-testid="fechamento-pdf"
            className="text-[11px] font-bold bg-accent-orange text-black px-5 py-2.5 rounded-full flex items-center gap-1.5">
            <Download className="w-3.5 h-3.5" /> Exportar PDF
          </a>
        </header>

        {n.resumo && (
          <section className="rounded-3xl border border-white/10 bg-[#101010] p-6" data-testid="fechamento-resumo">
            <div className="text-[10px] uppercase tracking-[0.18em] text-neutral-500 mb-2">Resumo executivo</div>
            <p className="text-sm sm:text-base text-neutral-200 leading-relaxed">{n.resumo}</p>
          </section>
        )}

        {open.comparison?.length > 0 && (
          <section data-testid="fechamento-comparativo">
            <div className="text-xs uppercase tracking-[0.18em] font-bold text-neutral-300 mb-3">Resultado contra o mês anterior</div>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              {open.comparison.map((c, i) => {
                const up = (c.delta_pct || 0) > 0;
                const Icon = c.delta_pct == null ? Minus : up ? TrendingUp : TrendingDown;
                return (
                  <motion.div key={c.key} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.03 }}
                    data-testid={`fechamento-metrica-${c.key}`} className="rounded-2xl border border-white/10 bg-[#131313] p-4">
                    <div className="text-[10px] uppercase tracking-[0.14em] text-neutral-500">{c.label}</div>
                    <div className="font-display text-2xl text-white mt-1">{show(c.value, c.unit)}</div>
                    <div className="text-[10px] mt-1.5 flex items-center gap-1 text-neutral-500">
                      <Icon className={`w-3 h-3 ${c.delta_pct == null ? "" : up ? "text-emerald-400" : "text-rose-400"}`} />
                      {c.delta_pct == null ? "sem base de comparação" : `${c.delta_pct > 0 ? "+" : ""}${c.delta_pct}% vs. mês anterior`}
                    </div>
                  </motion.div>
                );
              })}
            </div>
          </section>
        )}

        <div className="grid lg:grid-cols-2 gap-4">
          {BLOCKS.map((b) => (n[b.key] || []).length > 0 && (
            <section key={b.key} className="rounded-2xl border border-white/10 bg-[#131313] p-5" data-testid={`fechamento-${b.key}`}>
              <div className="flex items-center gap-2 mb-3">
                <b.icon className={`w-4 h-4 ${b.tone}`} />
                <span className="text-xs uppercase tracking-[0.18em] font-bold text-neutral-300">{b.label}</span>
              </div>
              <ul className="space-y-2">
                {n[b.key].map((t, i) => (
                  <li key={i} className="text-xs text-neutral-300 leading-relaxed flex gap-2">
                    <span className="text-accent-orange">—</span>{t}
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>

        <div className="grid lg:grid-cols-2 gap-4">
          <section className="rounded-2xl border border-white/10 bg-[#131313] p-5" data-testid="fechamento-entregas">
            <div className="text-xs uppercase tracking-[0.18em] font-bold text-neutral-300 mb-3">Entregas da Places no mês</div>
            <div className="grid grid-cols-2 gap-2.5">
              {Object.entries(open.deliveries || {}).map(([k, v]) => (
                <div key={k} className="border border-white/8 rounded-xl px-3 py-2.5">
                  <div className="font-display text-xl text-white">{v}</div>
                  <div className="text-[10px] text-neutral-500 capitalize">{k.replace(/_/g, " ")}</div>
                </div>
              ))}
            </div>
          </section>

          <section className="rounded-2xl border border-white/10 bg-[#131313] p-5" data-testid="fechamento-contrato">
            <div className="text-xs uppercase tracking-[0.18em] font-bold text-neutral-300 mb-3">Performance contratual</div>
            {(open.contracts || []).length ? open.contracts.map((c, i) => (
              <div key={i} className="mb-3 last:mb-0">
                <div className="flex items-baseline justify-between text-xs">
                  <span className="text-neutral-300">{c.ciclo}{c.numero ? ` · ${c.numero}` : ""}</span>
                  <span className="text-neutral-500">{c.vigencia_pct != null ? `${Math.round(c.vigencia_pct)}% da vigência` : "—"}</span>
                </div>
                <div className="h-1.5 rounded-full bg-white/8 overflow-hidden mt-1.5">
                  <div className="h-full bg-gradient-to-r from-accent-orange to-accent-yellow" style={{ width: `${Math.min(100, c.vigencia_pct || 0)}%` }} />
                </div>
                <div className="text-[10px] text-neutral-600 mt-1">{c.inicio} → {c.fim}</div>
              </div>
            )) : <div className="text-xs text-neutral-500">Nenhum contrato vigente neste escopo.</div>}
            <div className="text-[11px] text-neutral-400 mt-3 pt-3 border-t border-white/5">
              Investido no contrato no período: <b className="text-white">{fmtBRL(open.agency?.pago || open.agency?.faturado)}</b>
            </div>
          </section>
        </div>

        {(open.gaps || []).length > 0 && (
          <section className="rounded-2xl border border-dashed border-white/15 p-5" data-testid="fechamento-lacunas">
            <div className="text-[11px] text-neutral-400 flex items-start gap-2">
              <Info className="w-3.5 h-3.5 mt-0.5 text-accent-yellow shrink-0" />
              <span>
                {open.gaps.length} indicador(es) ficaram de fora por falta de dado no período: {open.gaps.join(", ")}.
              </span>
            </div>
          </section>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6" data-testid="cliente-fechamentos">
      <header>
        <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-accent-orange flex items-center gap-1.5">
          <FileBarChart className="w-3 h-3" /> Histórico permanente
        </div>
        <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight">Fechamento mensal</h1>
        <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl">
          Todo mês a plataforma consolida sozinha resultados, investimento, metas, contrato e entregas do período, compara
          com o mês anterior e publica a leitura executiva — com exportação em PDF.
        </p>
      </header>

      {!items && <div className="grid sm:grid-cols-3 gap-3">{[0, 1, 2].map((i) => <div key={i} className="h-36 rounded-2xl bg-white/[0.04] animate-pulse" />)}</div>}

      {items?.length === 0 && (
        <div className="rounded-3xl border border-dashed border-white/15 p-8 text-center" data-testid="fechamentos-vazio">
          <FileBarChart className="w-8 h-8 mx-auto text-neutral-700" />
          <div className="font-display text-lg mt-2">Nenhum fechamento publicado ainda</div>
          <p className="text-xs text-neutral-500 mt-1">
            O primeiro consolidado é gerado automaticamente na virada do mês com os dados disponíveis na conta.
          </p>
        </div>
      )}

      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {(items || []).map((r, i) => (
          <motion.button key={r.id} onClick={() => load(r.id)} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.04 }} data-testid={`fechamento-card-${r.period}`}
            className="text-left rounded-2xl border border-white/10 bg-[#131313] p-5 hover:border-accent-orange/60 transition-colors">
            <div className="text-[10px] uppercase tracking-[0.16em] text-neutral-500 flex items-center gap-1.5">
              <Package className="w-3 h-3" /> {r.product_name || "Toda a carteira"}
            </div>
            <div className="font-display text-xl text-white mt-1 capitalize">{r.period_label}</div>
            <p className="text-[11px] text-neutral-500 mt-2 leading-snug line-clamp-3">
              {(r.narrative?.resumo || "").slice(0, 180) || "Consolidado do período."}
            </p>
            <div className="text-[10px] uppercase tracking-widest text-accent-orange mt-3">abrir fechamento →</div>
          </motion.button>
        ))}
      </div>
    </div>
  );
}
