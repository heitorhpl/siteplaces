import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { Gauge, ArrowUpRight, Info } from "lucide-react";
import { clientApi } from "../lib/api";

const fmtBRL = (n) => new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 }).format(n || 0);
const fmtNum = (n) => new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 }).format(n || 0);
const show = (m) => (m.unit === "BRL" ? fmtBRL(m.value) : m.unit === "%" ? `${fmtNum(m.value)}%` : m.unit === "x" ? `${fmtNum(m.value)}×` : fmtNum(m.value));

// Os indicadores que a diretoria olha primeiro — o resto mora em Resultados & Retorno.
const PRIORITY = ["investimento_total", "cac_total", "cac_midia", "roi_operacao", "retorno_contrato",
  "roas", "ticket_medio", "vso", "conv_lead_venda", "cpl"];

/** Faixa executiva da Visão Geral, alimentada pela base única de dados. */
export default function ExecutiveBand() {
  const [data, setData] = useState(null);

  useEffect(() => {
    clientApi.get("/bi/overview").then(({ data }) => setData(data)).catch(() => setData(null));
  }, []);

  if (!data) return null;
  const picked = PRIORITY.map((k) => data.metrics.find((m) => m.key === k)).filter(Boolean).slice(0, 5);
  if (!picked.length) {
    return (
      <section className="rounded-3xl border border-dashed border-white/15 px-6 py-5 flex flex-wrap items-center gap-3" data-testid="dashboard-executivo-vazio">
        <Gauge className="w-5 h-5 text-neutral-600" />
        <div className="flex-1 min-w-[240px]">
          <div className="font-display text-lg text-white">Resultado da operação ainda sem dados</div>
          <p className="text-xs text-neutral-400">Lance ou importe investimento, leads e vendas para ver CAC, ROAS e retorno do contrato.</p>
        </div>
        <Link to="/cliente/dados" data-testid="dashboard-executivo-cta"
          className="text-[11px] font-bold bg-accent-orange text-black px-5 py-2.5 rounded-full">Alimentar a base</Link>
      </section>
    );
  }

  return (
    <section className="relative overflow-hidden rounded-3xl border border-white/10 bg-[#0E0E0E] px-5 sm:px-7 py-6" data-testid="dashboard-executivo">
      <div className="absolute -left-24 -bottom-24 w-72 h-72 rounded-full bg-accent-yellow/10 blur-3xl" />
      <div className="relative flex flex-wrap items-end justify-between gap-3 mb-4">
        <div>
          <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-accent-yellow flex items-center gap-1.5">
            <Gauge className="w-3 h-3" /> Resultado da operação
          </div>
          <h2 className="font-display text-xl md:text-2xl tracking-tight mt-1">Investimento, aquisição e retorno</h2>
        </div>
        <Link to="/cliente/bi" data-testid="dashboard-executivo-link"
          className="text-[10px] uppercase tracking-widest text-neutral-400 hover:text-accent-orange flex items-center gap-1">
          abrir análise completa <ArrowUpRight className="w-3 h-3" />
        </Link>
      </div>
      <div className="relative grid grid-cols-2 lg:grid-cols-5 gap-3">
        {picked.map((m, i) => (
          <motion.div key={m.key} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}
            data-testid={`dashboard-kpi-${m.key}`} className="rounded-2xl border border-white/8 bg-black/40 p-4">
            <div className="text-[10px] uppercase tracking-[0.14em] text-neutral-500">{m.label}</div>
            <div className="font-display text-2xl text-white mt-1">{show(m)}</div>
            <div className="text-[9px] text-neutral-600 mt-1 flex items-start gap-1 leading-snug">
              <Info className="w-2.5 h-2.5 mt-0.5 shrink-0" /> {m.formula}
            </div>
          </motion.div>
        ))}
      </div>
      {data.gaps?.length > 0 && (
        <div className="relative text-[10px] text-neutral-500 mt-3">
          Faltam dados para {data.gaps.length} indicador(es) —{" "}
          <Link to="/cliente/dados" className="text-accent-orange">completar a base</Link>.
        </div>
      )}
    </section>
  );
}
