import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Network, Building2, FileSignature, Rocket, Users, CornerDownRight, Landmark,
  Stamp, Boxes, Send, ArrowUpRight,
} from "lucide-react";
import { clientApi } from "../lib/api";

const fmtDate = (d) => (d ? new Date(`${String(d).slice(0, 10)}T12:00:00`).toLocaleDateString("pt-BR") : "—");

const STATUS_CLS = {
  Ativo: "text-emerald-400 border-emerald-400/40 bg-emerald-400/10",
  "Em renovação": "text-accent-yellow border-accent-yellow/40 bg-accent-yellow/10",
  Encerrado: "text-neutral-400 border-white/15",
  Suspenso: "text-rose-400 border-rose-400/40 bg-rose-400/10",
};

const KIND_CLS = {
  Campanha: "text-accent-orange border-accent-orange/40",
  Projeto: "text-sky-400 border-sky-400/40",
  "Ação": "text-accent-yellow border-accent-yellow/40",
};

/** Conta → Estrutura: a árvore real da parceria, do cliente até a ação. */
export default function Estrutura() {
  const [data, setData] = useState(null);

  useEffect(() => {
    clientApi.get("/hierarchy").then(({ data }) => setData(data)).catch(() => setData(null));
  }, []);

  if (!data) return <div className="h-64 rounded-3xl bg-white/[0.04] animate-pulse" data-testid="estrutura-loading" />;

  const { client, users, products, institutional_contracts: institutional, totals } = data;

  return (
    <div className="space-y-6" data-testid="cliente-estrutura">
      <header>
        <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-accent-orange flex items-center gap-1.5">
          <Network className="w-3 h-3" /> Conta
        </div>
        <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight">Estrutura da Conta</h1>
        <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl">
          Como tudo se organiza: a empresa e seus usuários, os produtos, os contratos de cada produto com seus ciclos
          de renovação e, dentro de cada ciclo, as campanhas, projetos e ações.
        </p>
      </header>

      {/* RAIZ: empresa cliente */}
      <section className="relative overflow-hidden rounded-3xl border border-white/10 bg-[#101010] px-5 sm:px-7 py-6" data-testid="estrutura-cliente">
        <div className="absolute -right-24 -top-24 w-72 h-72 rounded-full bg-accent-orange/10 blur-3xl" />
        <div className="relative flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="text-[10px] uppercase tracking-[0.18em] text-neutral-500">Empresa cliente</div>
            <h2 className="font-display text-2xl text-white tracking-tight">{client.company || "Sua empresa"}</h2>
            <div className="text-[11px] text-neutral-500 mt-0.5">
              {client.responsible_am && <>Atendimento: <b className="text-neutral-300">{client.responsible_am}</b> · </>}
              cliente desde {fmtDate(client.client_since)}
            </div>
          </div>
          <div className="flex flex-wrap gap-4 text-center">
            {[["Produtos", totals.products_active], ["Contratos", totals.contracts], ["Campanhas", totals.campaigns],
              ["Aprovações", totals.approvals_pending], ["Demandas", totals.demands_open]].map(([label, n]) => (
              <div key={label}>
                <div className="font-display text-2xl text-white">{n}</div>
                <div className="text-[9px] uppercase tracking-[0.16em] text-neutral-500">{label}</div>
              </div>
            ))}
          </div>
        </div>
        <div className="relative mt-4 pt-4 border-t border-white/8">
          <div className="text-[10px] uppercase tracking-[0.16em] text-neutral-500 flex items-center gap-1 mb-1.5">
            <Users className="w-3 h-3" /> Tem acesso a esta conta
          </div>
          <div className="flex flex-wrap gap-1.5">
            {users.map((u) => (
              <span key={u.email} data-testid={`estrutura-usuario-${u.email}`}
                className={`text-[11px] px-2.5 py-1 rounded-full border ${u.is_owner ? "border-accent-orange/50 text-accent-orange bg-accent-orange/10" : "border-white/12 text-neutral-300"}`}>
                {u.name} · {u.role}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* NÍVEL 1: produtos */}
      {products.map((p, i) => (
        <motion.section key={p.id} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}
          data-testid={`estrutura-produto-${p.id}`}
          className="rounded-2xl border border-white/10 bg-[#131313] overflow-hidden">
          <div className="px-5 py-4 flex flex-wrap items-center gap-3 border-b border-white/5">
            <div className="w-10 h-10 rounded-xl bg-accent-orange/10 border border-accent-orange/30 grid place-items-center shrink-0">
              <Building2 className="w-5 h-5 text-accent-orange" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2 flex-wrap">
                <h3 className="font-display text-lg text-white tracking-tight">{p.name}</h3>
                <span className={`text-[9px] font-bold uppercase tracking-widest px-2 py-0.5 rounded-full ${
                  p.status === "Ativo" ? "bg-emerald-400/15 text-emerald-400" : "bg-white/10 text-neutral-400"}`}>{p.status}</span>
                {p.current_cycle > 1 && (
                  <span className="text-[9px] uppercase tracking-widest px-2 py-0.5 rounded-full bg-white/8 text-neutral-300">
                    ciclo atual: renovação {p.current_cycle - 1}
                  </span>
                )}
              </div>
              <div className="text-[11px] text-neutral-500">{[p.type, p.city, p.stage].filter(Boolean).join(" · ")}</div>
            </div>
            <div className="flex items-center gap-3 text-[10px] text-neutral-500">
              <span className="flex items-center gap-1"><Boxes className="w-3 h-3" /> {p.files}</span>
              <span className="flex items-center gap-1"><Stamp className="w-3 h-3" /> {p.approvals_pending}</span>
              <span className="flex items-center gap-1"><Send className="w-3 h-3" /> {p.demands_open}</span>
              <Link to="/cliente/produtos" data-testid={`estrutura-ficha-${p.id}`}
                className="uppercase tracking-widest hover:text-accent-orange flex items-center gap-1">ficha <ArrowUpRight className="w-3 h-3" /></Link>
            </div>
          </div>

          {/* NÍVEL 2: contratos e ciclos */}
          <div className="px-5 py-4 space-y-3">
            {p.contracts.map((c) => (
              <div key={c.id} className="pl-4 border-l-2 border-white/10" data-testid={`estrutura-contrato-${c.id}`}>
                <div className="flex flex-wrap items-center gap-2">
                  <CornerDownRight className="w-3.5 h-3.5 text-neutral-600" />
                  <FileSignature className="w-3.5 h-3.5 text-accent-yellow" />
                  <span className="text-sm text-white font-semibold">{c.cycle}</span>
                  {c.number && <span className="text-[11px] font-mono text-neutral-500">{c.number}</span>}
                  <span className={`text-[9px] font-bold uppercase tracking-widest px-2 py-0.5 rounded-full border ${STATUS_CLS[c.status] || "border-white/15 text-neutral-400"}`}>{c.status}</span>
                  {c.is_umbrella && <span className="text-[9px] uppercase tracking-widest text-neutral-500">guarda-chuva</span>}
                  <span className="text-[11px] text-neutral-500">{fmtDate(c.start_date)} → {fmtDate(c.end_date)}</span>
                  <Link to={`/cliente/financeiro?product=${p.id}`} className="text-[10px] uppercase tracking-widest text-neutral-500 hover:text-accent-orange">
                    boletos e notas →
                  </Link>
                </div>
                {c.life?.pct != null && (
                  <div className="flex items-center gap-2 mt-1.5 max-w-sm">
                    <div className="h-1.5 rounded-full bg-white/8 flex-1 overflow-hidden">
                      <div className={`h-full ${c.life.phase === "reta_final" ? "bg-gradient-to-r from-accent-yellow to-rose-400" : "bg-gradient-to-r from-accent-orange to-accent-yellow"}`}
                        style={{ width: `${c.life.pct}%` }} />
                    </div>
                    <span className="text-[10px] font-mono text-neutral-500">{c.life.pct}%</span>
                  </div>
                )}

                {/* NÍVEL 3: campanhas, projetos e ações */}
                <div className="mt-2 ml-5 space-y-1.5">
                  {c.campaigns.map((cp) => (
                    <Link key={cp.id} to={`/cliente/acompanhamento?campaign=${cp.id}`} data-testid={`estrutura-campanha-${cp.id}`}
                      className="flex flex-wrap items-center gap-2 group">
                      <CornerDownRight className="w-3 h-3 text-neutral-700" />
                      <Rocket className="w-3 h-3 text-neutral-500 group-hover:text-accent-orange transition-colors" />
                      <span className={`text-[9px] font-bold uppercase tracking-widest px-1.5 py-0.5 rounded-full border ${KIND_CLS[cp.kind] || "border-white/15 text-neutral-400"}`}>{cp.kind}</span>
                      <span className="text-xs text-neutral-300 group-hover:text-white transition-colors">{cp.name}</span>
                      {cp.period && <span className="text-[10px] text-neutral-600">{cp.period}</span>}
                      {cp.approvals > 0 && <span className="text-[10px] text-neutral-500">· {cp.approvals} aprovação(ões)</span>}
                    </Link>
                  ))}
                  {!c.campaigns.length && (
                    <div className="text-[11px] text-neutral-600">nenhuma campanha, projeto ou ação neste ciclo</div>
                  )}
                </div>
              </div>
            ))}

            {!p.contracts.length && (
              <div className="text-[11px] text-neutral-500 border border-dashed border-white/12 rounded-xl py-4 px-4">
                Produto sem contrato vinculado. A Places cadastra o contrato no CMS e o ciclo aparece aqui.
              </div>
            )}

            {p.campaigns_unlinked?.length > 0 && (
              <div className="pl-4 border-l-2 border-dashed border-white/10" data-testid={`estrutura-soltas-${p.id}`}>
                <div className="text-[10px] uppercase tracking-widest text-neutral-500 mb-1">Sem contrato amarrado</div>
                <div className="flex flex-wrap gap-1.5">
                  {p.campaigns_unlinked.map((cp) => (
                    <span key={cp.id} className="text-[11px] px-2 py-0.5 rounded-full border border-white/12 text-neutral-400">
                      {cp.kind}: {cp.name}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </motion.section>
      ))}

      {/* Contratos institucionais: da incorporadora, não de um produto */}
      {institutional.length > 0 && (
        <section className="rounded-2xl border border-white/10 bg-[#131313] px-5 py-4" data-testid="estrutura-institucional">
          <div className="flex items-center gap-2 mb-3">
            <Landmark className="w-4 h-4 text-accent-yellow" />
            <span className="text-xs uppercase tracking-[0.18em] font-bold text-neutral-300">Contratos institucionais</span>
            <span className="text-[11px] text-neutral-500">da incorporadora — não pertencem a um produto</span>
          </div>
          <div className="space-y-2">
            {institutional.map((c) => (
              <div key={c.id} className="pl-4 border-l-2 border-white/10" data-testid={`estrutura-inst-${c.id}`}>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm text-white font-semibold">{c.cycle}</span>
                  {c.number && <span className="text-[11px] font-mono text-neutral-500">{c.number}</span>}
                  <span className={`text-[9px] font-bold uppercase tracking-widest px-2 py-0.5 rounded-full border ${STATUS_CLS[c.status] || "border-white/15"}`}>{c.status}</span>
                  <span className="text-[11px] text-neutral-500">{fmtDate(c.start_date)} → {fmtDate(c.end_date)}</span>
                </div>
                <div className="mt-1 ml-5 flex flex-wrap gap-1.5">
                  {c.campaigns.map((cp) => (
                    <span key={cp.id} className="text-[11px] px-2 py-0.5 rounded-full border border-white/12 text-neutral-400">{cp.kind}: {cp.name}</span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
