import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  FileBarChart, Bell, Lightbulb, Radar as RadarIcon, ArrowUpRight, Activity, Sparkles,
} from "lucide-react";
import { clientApi } from "../lib/api";

const SEV = {
  critico: "border-rose-500/40 text-rose-300",
  atencao: "border-accent-yellow/40 text-accent-yellow",
  boa_noticia: "border-emerald-500/40 text-emerald-300",
  info: "border-white/12 text-neutral-300",
};

/** Resumo executivo dinâmico da Visão Geral: fechamento, alertas, movimentos e radar. */
export default function StrategyDeck() {
  const [report, setReport] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [moves, setMoves] = useState([]);
  const [radar, setRadar] = useState(null);
  const [usage, setUsage] = useState(null);

  useEffect(() => {
    clientApi.get("/reports").then(({ data }) => setReport((data.items || [])[0] || null)).catch(() => {});
    clientApi.get("/notifications", { params: { unread_only: true } }).then(({ data }) => setAlerts(data.items || [])).catch(() => {});
    clientApi.get("/recommendations").then(({ data }) => setMoves((data.items || []).filter((m) => ["nova", "em análise"].includes(m.status)))).catch(() => {});
    clientApi.get("/radar", { params: { days: 45 } }).then(({ data }) => setRadar(data)).catch(() => {});
    clientApi.get("/adoption", { params: { days: 30 } }).then(({ data }) => setUsage(data)).catch(() => {});
  }, []);

  const cards = [
    {
      id: "fechamento", icon: FileBarChart, label: "Fechamento mensal", to: "/cliente/fechamentos",
      head: report ? report.period_label : "ainda sem fechamento",
      note: report ? (report.narrative?.resumo || "").slice(0, 150) : "O primeiro consolidado é publicado no fechamento do mês.",
      cta: report ? "Ler o fechamento" : "Ver como funciona",
    },
    {
      id: "alertas", icon: Bell, label: "Alertas abertos", to: "/cliente/alertas",
      head: alerts.length ? `${alerts.length} para olhar` : "nada pendente",
      note: alerts.length ? alerts[0].title : "Nenhum alerta aberto no momento.",
      cta: "Abrir central",
    },
    {
      id: "movimentos", icon: Lightbulb, label: "Próximos movimentos", to: "/cliente/movimentos",
      head: moves.length ? `${moves.length} em avaliação` : "sem recomendação nova",
      note: moves.length ? moves[0].title : "As recomendações aparecem conforme os dados evoluem.",
      cta: "Ver recomendações",
    },
    {
      id: "radar", icon: RadarIcon, label: "Radar de mercado", to: "/cliente/radar",
      head: radar?.new_count ? `${radar.new_count} novidades` : "sem material novo",
      note: radar?.items?.[0] ? `${radar.items[0].source_label}: ${radar.items[0].title}` : "Pesquisas, tendências e publicações entram aqui.",
      cta: "Abrir radar",
    },
  ];

  return (
    <section className="space-y-3" data-testid="dashboard-estrategia">
      <div className="flex items-center gap-2.5">
        <Sparkles className="w-4 h-4 text-accent-orange" />
        <span className="text-xs uppercase tracking-[0.18em] font-bold text-neutral-300">O que merece sua atenção agora</span>
        <div className="h-px bg-white/8 flex-1" />
        <Link to="/cliente/analista" data-testid="dashboard-analista-link"
          className="text-[10px] uppercase tracking-widest text-accent-orange hover:text-accent-yellow flex items-center gap-1">
          perguntar aos dados <ArrowUpRight className="w-3 h-3" />
        </Link>
      </div>

      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {cards.map((c, i) => (
          <motion.div key={c.id} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}
            data-testid={`dashboard-card-${c.id}`}
            className="group rounded-2xl border border-white/10 bg-[#121212] p-4 flex flex-col hover:border-accent-orange/50 transition-colors">
            <div className="flex items-center gap-2 text-[10px] uppercase tracking-[0.16em] text-neutral-500">
              <c.icon className="w-3.5 h-3.5 text-accent-yellow" /> {c.label}
            </div>
            <div className="font-display text-lg text-white mt-1.5 capitalize">{c.head}</div>
            <p className="text-[11px] text-neutral-500 mt-1 leading-snug flex-1">{c.note}</p>
            <Link to={c.to} data-testid={`dashboard-card-${c.id}-cta`}
              className="mt-3 text-[10px] font-bold uppercase tracking-widest text-accent-orange flex items-center gap-1">
              {c.cta} <ArrowUpRight className="w-3 h-3" />
            </Link>
          </motion.div>
        ))}
      </div>

      {alerts.length > 0 && (
        <div className="flex flex-wrap gap-2" data-testid="dashboard-alertas-chips">
          {alerts.slice(0, 4).map((a) => (
            <Link key={a.id} to={a.link || "/cliente/alertas"} data-testid={`dashboard-alerta-${a.id}`}
              className={`text-[11px] px-3 py-1.5 rounded-full border bg-black/40 hover:bg-white/5 transition ${SEV[a.severity] || SEV.info}`}>
              {a.title}
            </Link>
          ))}
        </div>
      )}

      {usage?.visits > 0 && (
        <div className="flex items-center gap-2 text-[10px] text-neutral-600" data-testid="dashboard-adocao">
          <Activity className="w-3 h-3" />
          {usage.visits} acessos da sua equipe nos últimos {usage.days} dias em {usage.active_days} dia(s) diferentes
          {usage.users?.length > 1 ? ` · ${usage.users.length} usuários ativos` : ""}
        </div>
      )}
    </section>
  );
}
