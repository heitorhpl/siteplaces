import React, { useEffect, useState, useMemo } from "react";
import { motion } from "framer-motion";
import {
  Building2, TrendingUp, Users, FileCheck2, Calendar, DollarSign, Layers,
  MousePointerClick, Presentation, ClipboardCheck, Video, Award, Sparkles,
} from "lucide-react";
import { clientApi } from "../lib/api";
import { useClientAuth } from "../lib/auth";
import { Link } from "react-router-dom";

const fmtBRL = (n) => new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 }).format(n || 0);
const fmtInt = (n) => new Intl.NumberFormat("pt-BR").format(n || 0);

export default function ClientDashboard() {
  const { user } = useClientAuth();
  const [stats, setStats] = useState(null);
  const [campaigns, setCampaigns] = useState([]);
  const [products, setProducts] = useState([]);
  const [campaignFilter, setCampaignFilter] = useState("");
  const [deptFilter, setDeptFilter] = useState("");
  const [periodFilter, setPeriodFilter] = useState("ano");
  const [meta, setMeta] = useState(null);
  const [google, setGoogle] = useState(null);

  useEffect(() => {
    (async () => {
      const [{ data: s }, { data: c }, { data: p }, { data: m }, { data: g }] = await Promise.all([
        clientApi.get("/dashboard", { params: { campaign_id: campaignFilter || undefined, department: deptFilter || undefined } }),
        clientApi.get("/campaigns"),
        clientApi.get("/products"),
        clientApi.get("/integrations/meta").catch(() => ({ data: null })),
        clientApi.get("/integrations/google").catch(() => ({ data: null })),
      ]);
      setStats(s); setCampaigns(c); setProducts(p); setMeta(m); setGoogle(g);
    })();
  }, [campaignFilter, deptFilter]);

  const cards = useMemo(() => stats ? [
    { icon: Presentation, label: "Campanhas", value: fmtInt(stats.counts.campaigns), color: "from-blue-500/20 to-blue-500/5", accent: "text-blue-400" },
    { icon: Building2, label: "Produtos", value: fmtInt(stats.counts.products), color: "from-purple-500/20 to-purple-500/5", accent: "text-purple-400" },
    { icon: FileCheck2, label: "Peças Entregues", value: fmtInt(stats.counts.pieces_delivered), color: "from-green-500/20 to-green-500/5", accent: "text-green-400" },
    { icon: ClipboardCheck, label: "Planejamentos", value: fmtInt(stats.counts.plans), color: "from-teal-500/20 to-teal-500/5", accent: "text-teal-400" },
    { icon: MousePointerClick, label: "Leads Gerados", value: fmtInt(stats.counts.leads), color: "from-orange-500/20 to-orange-500/5", accent: "text-accent-orange" },
    { icon: Calendar, label: "Reuniões", value: fmtInt(stats.counts.meetings), color: "from-pink-500/20 to-pink-500/5", accent: "text-pink-400" },
    { icon: Award, label: "Unidades Vendidas", value: fmtInt(stats.counts.units_sold), color: "from-amber-500/20 to-amber-500/5", accent: "text-accent-yellow" },
    { icon: DollarSign, label: "CPL Total", value: fmtBRL(stats.financial.cpl_total), color: "from-emerald-500/20 to-emerald-500/5", accent: "text-emerald-400" },
  ] : [], [stats]);

  const investmentBreakdown = stats ? [
    { label: "Mídia", value: stats.financial.invested_media },
    { label: "Tráfego Pago", value: stats.financial.invested_paid_traffic },
    { label: "Produção Gráfica", value: stats.financial.invested_production_graphic },
    { label: "Produção AV", value: stats.financial.invested_production_av },
    { label: "Eventos", value: stats.financial.invested_production_events },
    { label: "Ações", value: stats.financial.invested_production_actions },
  ] : [];
  const investmentTotal = investmentBreakdown.reduce((s, r) => s + (r.value || 0), 0);

  return (
    <div className="space-y-8" data-testid="cliente-dashboard-page">
      {/* HEADER */}
      <div className="flex flex-wrap justify-between items-end gap-4">
        <div>
          <div className="text-xs uppercase tracking-widest text-accent-orange mb-1">Bem-vindo(a)</div>
          <h1 className="font-display text-3xl md:text-5xl leading-tight">
            {user?.name || user?.company || user?.email}<span className="text-accent-orange">.</span>
          </h1>
          <div className="mt-2 text-sm text-neutral-400 flex flex-wrap gap-x-6 gap-y-1" data-testid="cliente-header-meta">
            {stats?.user_summary?.responsible_am && <span>Atendimento: <b className="text-white">{stats.user_summary.responsible_am}</b></span>}
            {stats?.user_summary?.client_since && <span>Cliente desde: <b className="text-white">{new Date(stats.user_summary.client_since).toLocaleDateString("pt-BR")}</b></span>}
          </div>
        </div>
      </div>

      {/* FILTERS */}
      <div className="grid md:grid-cols-3 gap-3 border border-white/10 rounded-xl p-4 bg-white/[0.02]" data-testid="cliente-filters">
        <div>
          <label className="text-[10px] uppercase tracking-widest text-neutral-500">Campanha</label>
          <select value={campaignFilter} onChange={(e) => setCampaignFilter(e.target.value)}
            data-testid="filter-campaign"
            className="mt-1 w-full bg-black border border-white/10 rounded-lg px-3 py-2 text-sm">
            <option value="">Visão Geral (todas)</option>
            {campaigns.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </div>
        <div>
          <label className="text-[10px] uppercase tracking-widest text-neutral-500">Departamento</label>
          <select value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)}
            data-testid="filter-department"
            className="mt-1 w-full bg-black border border-white/10 rounded-lg px-3 py-2 text-sm">
            <option value="">Todos</option>
            {["Atendimento","Planejamento/Estratégia","Criação","Mídia","Tráfego Pago","Produção"].map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
        </div>
        <div>
          <label className="text-[10px] uppercase tracking-widest text-neutral-500">Período</label>
          <select value={periodFilter} onChange={(e) => setPeriodFilter(e.target.value)}
            data-testid="filter-period"
            className="mt-1 w-full bg-black border border-white/10 rounded-lg px-3 py-2 text-sm">
            <option value="ano">Ano</option>
            <option value="semestre">Semestre</option>
            <option value="mes">Mês</option>
          </select>
        </div>
      </div>

      {/* KPI CARDS */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 md:gap-4" data-testid="cliente-kpi-grid">
        {cards.map((c, i) => (
          <motion.div
            key={c.label} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }}
            className={`relative overflow-hidden border border-white/10 rounded-xl p-4 md:p-5 bg-gradient-to-br ${c.color}`}
            data-testid={`kpi-${c.label.toLowerCase().replace(/\s/g,"-")}`}
          >
            <div className={`w-9 h-9 rounded-lg bg-black/40 flex items-center justify-center mb-3 ${c.accent}`}>
              <c.icon className="w-4 h-4" />
            </div>
            <div className="text-[10px] uppercase tracking-widest text-neutral-400 mb-1">{c.label}</div>
            <div className="font-display text-2xl md:text-3xl">{c.value}</div>
          </motion.div>
        ))}
      </div>

      {/* FINANCIAL PANEL */}
      <div className="grid lg:grid-cols-2 gap-4">
        <div className="border border-white/10 rounded-xl p-6 bg-white/[0.02]" data-testid="cliente-financial-panel">
          <div className="text-xs uppercase tracking-widest text-accent-orange mb-4">Financeiro (por Produto)</div>
          <div className="grid grid-cols-2 gap-4 mb-4">
            <div className="border border-green-500/20 rounded-lg p-4 bg-green-500/5">
              <div className="text-[10px] uppercase tracking-widest text-green-400 mb-1">Pago</div>
              <div className="font-display text-2xl">{fmtBRL(stats?.financial?.paid)}</div>
            </div>
            <div className="border border-red-500/20 rounded-lg p-4 bg-red-500/5">
              <div className="text-[10px] uppercase tracking-widest text-red-400 mb-1">Devido</div>
              <div className="font-display text-2xl">{fmtBRL(stats?.financial?.due)}</div>
            </div>
          </div>
        </div>

        <div className="border border-white/10 rounded-xl p-6 bg-white/[0.02]" data-testid="cliente-investment-panel">
          <div className="flex justify-between items-baseline mb-4">
            <div className="text-xs uppercase tracking-widest text-accent-orange">Investimento em Mídia & Produção</div>
            <div className="font-display text-xl">{fmtBRL(investmentTotal)}</div>
          </div>
          <div className="space-y-2">
            {investmentBreakdown.map((r) => {
              const pct = investmentTotal > 0 ? Math.round((r.value / investmentTotal) * 100) : 0;
              return (
                <div key={r.label}>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-neutral-400">{r.label}</span>
                    <span className="font-semibold">{fmtBRL(r.value)} · {pct}%</span>
                  </div>
                  <div className="h-1.5 bg-white/5 rounded overflow-hidden">
                    <div className="h-full bg-gradient-to-r from-accent-orange to-accent-yellow" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* INTEGRAÇÕES: META E GOOGLE (placeholder) */}
      <div className="grid md:grid-cols-2 gap-4" data-testid="cliente-integrations">
        <div className="border border-white/10 rounded-xl p-5 bg-white/[0.02]">
          <div className="flex items-center justify-between mb-3">
            <div className="text-xs uppercase tracking-widest text-accent-orange">Meta Ads {meta?.source === "demo" && <span className="ml-1 text-neutral-500 lowercase">(demo)</span>}</div>
            <TrendingUp className="w-4 h-4 text-neutral-500" />
          </div>
          {meta && (
            <div className="grid grid-cols-3 gap-3 text-center">
              <div><div className="font-display text-lg">{fmtInt(meta.data.impressions)}</div><div className="text-[10px] text-neutral-500 uppercase tracking-widest">Impressões</div></div>
              <div><div className="font-display text-lg">{fmtInt(meta.data.clicks)}</div><div className="text-[10px] text-neutral-500 uppercase tracking-widest">Cliques</div></div>
              <div><div className="font-display text-lg">{fmtBRL(meta.data.spend)}</div><div className="text-[10px] text-neutral-500 uppercase tracking-widest">Gasto</div></div>
            </div>
          )}
        </div>
        <div className="border border-white/10 rounded-xl p-5 bg-white/[0.02]">
          <div className="flex items-center justify-between mb-3">
            <div className="text-xs uppercase tracking-widest text-accent-orange">Google Analytics {google?.source === "demo" && <span className="ml-1 text-neutral-500 lowercase">(demo)</span>}</div>
            <Sparkles className="w-4 h-4 text-neutral-500" />
          </div>
          {google && (
            <div className="grid grid-cols-3 gap-3 text-center">
              <div><div className="font-display text-lg">{fmtInt(google.data.sessions)}</div><div className="text-[10px] text-neutral-500 uppercase tracking-widest">Sessões</div></div>
              <div><div className="font-display text-lg">{fmtInt(google.data.users)}</div><div className="text-[10px] text-neutral-500 uppercase tracking-widest">Usuários</div></div>
              <div><div className="font-display text-lg">{fmtInt(google.data.conversions)}</div><div className="text-[10px] text-neutral-500 uppercase tracking-widest">Conversões</div></div>
            </div>
          )}
        </div>
      </div>

      {/* PRODUTOS ATIVOS */}
      <div>
        <div className="text-xs uppercase tracking-widest text-accent-orange mb-3">Seus Produtos Imobiliários</div>
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {products.map((p) => (
            <Link key={p.id} to={`/cliente/projetos?product=${p.id}`} className="group block border border-white/10 rounded-xl overflow-hidden hover:border-accent-orange transition-colors" data-testid={`product-card-${p.id}`}>
              <div className="aspect-video bg-neutral-900 relative overflow-hidden">
                {p.photo && <img src={p.photo} alt={p.name} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500" />}
              </div>
              <div className="p-4">
                <div className="font-display text-lg leading-tight">{p.name}</div>
                <div className="text-xs text-neutral-500 mt-1">{p.type} · {p.city}</div>
                {p.vgv && <div className="mt-2 text-xs text-accent-yellow"><b>VGV:</b> {p.vgv}</div>}
              </div>
            </Link>
          ))}
          {products.length === 0 && <div className="col-span-full text-sm text-neutral-500 border border-dashed border-white/10 rounded-xl p-8 text-center">Nenhum produto cadastrado ainda.</div>}
        </div>
      </div>
    </div>
  );
}
