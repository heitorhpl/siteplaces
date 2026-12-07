import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { Building2, Activity, Users, TimerReset, ArrowUpRight } from "lucide-react";
import { clientApi } from "../lib/api";

const fmtDate = (d) => (d ? new Date(`${String(d).slice(0, 10)}T12:00:00`).toLocaleDateString("pt-BR") : "—");

const PHASE = {
  vigente: { label: "Contrato vigente", cls: "text-emerald-400" },
  reta_final: { label: "Reta final — renovação à vista", cls: "text-accent-yellow" },
  encerrado: { label: "Ciclo encerrado", cls: "text-rose-400" },
  futuro: { label: "Ainda não iniciado", cls: "text-neutral-400" },
  sem_datas: { label: "Sem datas no contrato", cls: "text-neutral-500" },
  sem_contrato: { label: "Sem contrato cadastrado", cls: "text-neutral-500" },
};

/** Faixa larga da Visão Geral: produto ativo, ciclo e barra de vida do contrato. */
export default function ActiveProductsStrip() {
  const [rows, setRows] = useState(null);
  const [account, setAccount] = useState(null);

  useEffect(() => {
    clientApi.get("/contracts/lifecycle").then(({ data }) => setRows(data.products || [])).catch(() => setRows([]));
    clientApi.get("/account").then(({ data }) => setAccount(data)).catch(() => {});
  }, []);

  if (!rows) return <div className="h-40 rounded-3xl bg-white/[0.04] animate-pulse" />;

  return (
    <section className="relative overflow-hidden rounded-3xl border border-white/10 bg-[#101010]" data-testid="dashboard-produtos-ativos">
      <div className="absolute -left-20 -top-24 w-72 h-72 rounded-full bg-accent-orange/10 blur-3xl" />
      <div className="relative px-5 sm:px-7 py-6">
        <div className="flex flex-wrap items-end justify-between gap-3 mb-5">
          <div>
            <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-accent-orange flex items-center gap-1.5">
              <Activity className="w-3 h-3" /> Produtos ativos & ciclo de contrato
            </div>
            <h2 className="font-display text-xl md:text-2xl tracking-tight mt-1">
              {rows.length} produto{rows.length === 1 ? "" : "s"} em operação
            </h2>
          </div>
          {account?.users?.length > 0 && (
            <div className="text-right" data-testid="dashboard-account-users">
              <div className="text-[10px] uppercase tracking-[0.18em] text-neutral-500 flex items-center justify-end gap-1">
                <Users className="w-3 h-3" /> Tem acesso a esta conta
              </div>
              <div className="text-xs text-neutral-300 mt-1 flex flex-wrap justify-end gap-1.5">
                {account.users.map((u) => (
                  <span key={u.email} title={`${u.email} · ${u.role}`}
                    className={`px-2 py-1 rounded-full border text-[11px] ${
                      u.is_me ? "border-accent-orange/60 text-accent-orange bg-accent-orange/10" : "border-white/12 text-neutral-300"
                    }`}>
                    {u.name}{u.is_owner ? " ·  responsável" : ""}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="space-y-3">
          {rows.map((r, i) => {
            const life = r.life || {};
            const phase = PHASE[life.phase] || PHASE.sem_contrato;
            return (
              <motion.div key={r.product_id} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.06 }}
                data-testid={`produto-ciclo-${r.product_id}`}
                className="group rounded-2xl border border-white/8 bg-black/30 px-4 py-3.5 hover:border-white/20 transition-colors">
                <div className="flex flex-wrap items-center gap-3">
                  <div className="w-9 h-9 rounded-lg bg-accent-orange/10 border border-accent-orange/25 grid place-items-center shrink-0">
                    <Building2 className="w-4 h-4 text-accent-orange" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-display text-base text-white">{r.name}</span>
                      {r.contract?.cycle && (
                        <span className="text-[9px] font-bold uppercase tracking-widest px-2 py-0.5 rounded-full bg-white/8 text-neutral-300">
                          {r.contract.cycle}{r.contract.is_umbrella ? " · guarda-chuva" : ""}
                        </span>
                      )}
                      {r.cycles_total > 1 && (
                        <span className="text-[10px] text-neutral-500">{r.cycles_total} ciclos no histórico</span>
                      )}
                    </div>
                    <div className="text-[11px] text-neutral-500">
                      {[r.type, r.city, r.stage].filter(Boolean).join(" · ")}
                    </div>
                  </div>
                  <Link to={`/cliente/financeiro?product=${r.product_id}`} data-testid={`produto-ciclo-link-${r.product_id}`}
                    className="text-[10px] uppercase tracking-widest text-neutral-500 hover:text-accent-orange flex items-center gap-1 shrink-0">
                    contrato <ArrowUpRight className="w-3 h-3" />
                  </Link>
                </div>

                <div className="mt-3 flex items-center gap-3">
                  <div className="relative h-2 rounded-full bg-white/8 flex-1 overflow-hidden">
                    {life.pct != null && (
                      <motion.div initial={{ width: 0 }} animate={{ width: `${life.pct}%` }} transition={{ duration: 1, ease: "easeOut" }}
                        className={`h-full ${life.phase === "reta_final" ? "bg-gradient-to-r from-accent-yellow to-rose-400" : "bg-gradient-to-r from-accent-orange to-accent-yellow"}`} />
                    )}
                  </div>
                  <span className="text-[10px] font-mono text-neutral-400 shrink-0 w-10 text-right">
                    {life.pct != null ? `${life.pct}%` : "—"}
                  </span>
                </div>
                <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[10px]">
                  <span className={`font-bold uppercase tracking-widest ${phase.cls}`}>{phase.label}</span>
                  {r.contract && (
                    <span className="text-neutral-500">
                      {fmtDate(r.contract.start_date)} → {fmtDate(r.contract.end_date)}
                    </span>
                  )}
                  {life.days_left > 0 && (
                    <span className="text-neutral-400 flex items-center gap-1">
                      <TimerReset className="w-2.5 h-2.5" /> faltam {life.days_left} dias
                    </span>
                  )}
                </div>
              </motion.div>
            );
          })}
          {!rows.length && (
            <div className="border border-dashed border-white/12 rounded-2xl py-8 text-center text-xs text-neutral-500" data-testid="produtos-ativos-vazio">
              Nenhum produto ativo. Cadastre em <Link to="/cliente/produtos" className="text-accent-orange">Conta → Produtos</Link>.
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
