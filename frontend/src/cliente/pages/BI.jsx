import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Gauge, Coins, Crosshair, Filter, TrendingUp, Building2, Target, Info,
  AlertTriangle, Database, ArrowUpRight,
} from "lucide-react";
import { clientApi } from "../lib/api";
import ScopeFilter from "../components/ScopeFilter";

const fmtBRL = (n) => new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 }).format(n || 0);
const fmtNum = (n) => new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 }).format(n || 0);

const GROUPS = [
  { id: "Investimento", icon: Coins, hint: "quanto entrou de verba, produção e contrato no período" },
  { id: "Aquisição", icon: Crosshair, hint: "o que cada mil impressões, clique e lead custou" },
  { id: "Funil", icon: Filter, hint: "como o lead caminha até a venda" },
  { id: "Retorno", icon: TrendingUp, hint: "custo de aquisição e retorno sobre o investido" },
  { id: "Imobiliário", icon: Building2, hint: "VGV, VSO, estoque e ticket" },
  { id: "Metas", icon: Target, hint: "realizado contra a meta acordada" },
];

const show = (m) => (m.unit === "BRL" ? fmtBRL(m.value) : m.unit === "%" ? `${fmtNum(m.value)}%` : m.unit === "x" ? `${fmtNum(m.value)}×` : fmtNum(m.value));

/** Resultados & Retorno: investimento ligado a venda, VGV e retorno real. */
export default function BI() {
  const [scope, setScope] = useState({ product_id: "", contract_id: "", campaign_id: "", frm: "", to: "" });
  const [data, setData] = useState(null);

  const load = useCallback(() => {
    setData(null);
    clientApi.get("/bi/overview", { params: scope }).then(({ data }) => setData(data)).catch(() => setData(null));
  }, [scope]);

  useEffect(() => { load(); }, [load]);

  const align = data?.alignment || {};

  return (
    <div className="space-y-6" data-testid="cliente-bi">
      <header>
        <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-accent-orange flex items-center gap-1.5">
          <Gauge className="w-3 h-3" /> Inteligência de negócio
        </div>
        <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight">Resultados & Retorno</h1>
        <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl">
          Cada indicador mostra de onde veio e como foi calculado. O investimento na agência sai do contrato e dos
          boletos já cadastrados — nada é digitado duas vezes.
        </p>
      </header>

      <ScopeFilter value={scope} onChange={setScope} testid="bi" />

      {!data && <div className="grid sm:grid-cols-4 gap-3">{[0, 1, 2, 3].map((i) => <div key={i} className="h-28 rounded-2xl bg-white/[0.04] animate-pulse" />)}</div>}

      {data && (
        <>
          {/* alinhamento: tempo x verba x meta */}
          <section className="rounded-2xl border border-white/10 bg-[#101010] px-5 py-5" data-testid="bi-alinhamento">
            <div className="text-[10px] uppercase tracking-[0.18em] text-neutral-500 mb-3">
              Contrato, verba e meta caminhando juntos
            </div>
            <div className="grid sm:grid-cols-3 gap-4">
              {[["Vigência do contrato", align.contrato_pct, "do tempo contratado já correu"],
                ["Verba de mídia realizada", align.investimento_pct, "do planejado foi investido"],
                ["Metas comerciais", align.meta_pct, "da meta acordada foi atingida"]].map(([label, pct, hint]) => (
                <div key={label}>
                  <div className="flex items-baseline justify-between">
                    <span className="text-[11px] text-neutral-400">{label}</span>
                    <span className="font-display text-xl text-white">{pct == null ? "—" : `${fmtNum(pct)}%`}</span>
                  </div>
                  <div className="h-1.5 rounded-full bg-white/8 overflow-hidden mt-1.5">
                    <motion.div initial={{ width: 0 }} animate={{ width: `${Math.min(100, pct || 0)}%` }} transition={{ duration: 0.8 }}
                      className="h-full bg-gradient-to-r from-accent-orange to-accent-yellow" />
                  </div>
                  <div className="text-[10px] text-neutral-600 mt-1">{pct == null ? "sem dado suficiente" : hint}</div>
                </div>
              ))}
            </div>
          </section>

          {/* indicadores por grupo */}
          {GROUPS.map((g) => {
            const list = data.metrics.filter((m) => m.group === g.id);
            if (!list.length) return null;
            return (
              <section key={g.id} data-testid={`bi-grupo-${g.id.toLowerCase()}`}>
                <div className="flex items-center gap-2.5 mb-3">
                  <g.icon className="w-4 h-4 text-accent-yellow" />
                  <span className="text-xs uppercase tracking-[0.18em] font-bold text-neutral-300">{g.id}</span>
                  <span className="text-[11px] text-neutral-600 hidden sm:inline">{g.hint}</span>
                  <div className="h-px bg-white/8 flex-1" />
                </div>
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
                  {list.map((m, i) => (
                    <motion.div key={m.key} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.03 }}
                      data-testid={`bi-metrica-${m.key}`}
                      className="group rounded-2xl border border-white/10 bg-[#131313] p-4 hover:border-accent-orange/50 transition-colors">
                      <div className="text-[10px] uppercase tracking-[0.14em] text-neutral-500">{m.label}</div>
                      <div className="font-display text-2xl text-white mt-1">{show(m)}</div>
                      <div className="text-[10px] text-neutral-600 mt-1.5 leading-snug flex items-start gap-1">
                        <Info className="w-2.5 h-2.5 mt-0.5 shrink-0" /> {m.formula}
                      </div>
                      {m.note && <div className="text-[10px] text-accent-yellow/80 mt-1 leading-snug">{m.note}</div>}
                    </motion.div>
                  ))}
                </div>
              </section>
            );
          })}

          {/* origens e lacunas */}
          <div className="grid lg:grid-cols-2 gap-4">
            <section className="rounded-2xl border border-white/10 bg-[#131313] p-5" data-testid="bi-origens">
              <div className="flex items-center gap-2 mb-3">
                <Database className="w-4 h-4 text-accent-orange" />
                <span className="text-xs uppercase tracking-[0.18em] font-bold text-neutral-300">Dados usados</span>
              </div>
              <div className="space-y-1.5">
                {data.inputs.map((i) => (
                  <div key={i.key} className="flex items-center gap-2 text-xs" data-testid={`bi-input-${i.key}`}>
                    <span className="flex-1 text-neutral-300">{i.label}</span>
                    <span className="font-mono text-neutral-400">{i.unit === "BRL" ? fmtBRL(i.value) : fmtNum(i.value)}</span>
                    <span className="text-[9px] uppercase tracking-widest text-neutral-600 border border-white/10 rounded-full px-2 py-0.5">
                      {i.sources.join(" · ") || "manual"}
                    </span>
                  </div>
                ))}
                {data.agency?.faturado > 0 && (
                  <div className="flex items-center gap-2 text-xs pt-2 mt-2 border-t border-white/5">
                    <span className="flex-1 text-neutral-300">Contrato com a Places (boletos)</span>
                    <span className="font-mono text-neutral-400">{fmtBRL(data.agency.pago || data.agency.faturado)}</span>
                    <span className="text-[9px] uppercase tracking-widest text-accent-yellow border border-accent-yellow/30 rounded-full px-2 py-0.5">contrato</span>
                  </div>
                )}
                {!data.inputs.length && (
                  <div className="text-xs text-neutral-500">
                    Nenhum dado lançado neste escopo ainda. Comece em{" "}
                    <Link to="/cliente/dados" className="text-accent-orange">Dados & Integrações</Link>.
                  </div>
                )}
                {data.conflicts?.length > 0 && (
                  <div className="text-[11px] text-accent-yellow mt-2">
                    {data.conflicts.length} divergência(s) entre fontes — valeu sempre a fonte de maior confiança.
                  </div>
                )}
              </div>
            </section>

            <section className="rounded-2xl border border-white/10 bg-[#131313] p-5" data-testid="bi-lacunas">
              <div className="flex items-center gap-2 mb-3">
                <AlertTriangle className={`w-4 h-4 ${data.gaps.length ? "text-accent-yellow" : "text-emerald-400"}`} />
                <span className="text-xs uppercase tracking-[0.18em] font-bold text-neutral-300">
                  O que falta para destravar indicadores
                </span>
              </div>
              {data.gaps.length ? (
                <>
                  <div className="flex flex-wrap gap-1.5">
                    {data.gaps.map((g) => (
                      <span key={g} className="text-[11px] px-2.5 py-1 rounded-full border border-white/12 text-neutral-400">{g}</span>
                    ))}
                  </div>
                  <Link to="/cliente/dados" data-testid="bi-ir-dados"
                    className="inline-flex items-center gap-1.5 mt-4 text-[11px] font-bold text-accent-orange">
                    lançar ou importar esses dados <ArrowUpRight className="w-3 h-3" />
                  </Link>
                </>
              ) : (
                <div className="text-xs text-neutral-400">Tudo que o cálculo precisa está disponível neste escopo.</div>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  );
}
