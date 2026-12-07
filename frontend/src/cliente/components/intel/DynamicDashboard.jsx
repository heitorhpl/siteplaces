import React, { useState } from "react";
import { motion } from "framer-motion";
import {
  ResponsiveContainer, AreaChart, Area, BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, LabelList,
} from "recharts";
import {
  Database, Banknote, TrendingUp, User, Wallet, Star, Clock, Megaphone,
  Target, Percent, Calculator, Home, AlertTriangle, Columns3, MapPin,
} from "lucide-react";
import { fmt, fmtFull, TONES, CHART_COLORS } from "./format";
import CascadeChart from "./CascadeChart";

const ICONS = { database: Database, banknote: Banknote, "trending-up": TrendingUp, user: User, wallet: Wallet, star: Star, clock: Clock, megaphone: Megaphone, target: Target, percent: Percent, calculator: Calculator, home: Home, "map-pin": MapPin };

function KpiCard({ kpi, i }) {
  const tone = TONES[kpi.tone] || TONES.orange;
  const Icon = ICONS[kpi.icon] || Database;
  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }}
      data-testid={`intel-kpi-${i}`}
      className="border border-white/10 hover:border-accent-orange/40 rounded-xl p-4 sm:p-5 bg-gradient-to-br from-white/[0.035] to-white/[0.005] transition-all group relative overflow-hidden">
      <div className={`w-9 h-9 rounded-lg ${tone.bg} border border-white/5 grid place-items-center mb-3`}>
        <Icon className={`w-4 h-4 ${tone.text}`} />
      </div>
      <div className="text-[10px] uppercase tracking-widest text-neutral-400 font-medium">{kpi.label}</div>
      <div className="font-display text-2xl sm:text-3xl font-black tracking-tight text-white group-hover:text-accent-yellow transition-colors mt-1"
        title={fmtFull(kpi.value, kpi.format)}>
        {fmt(kpi.value, kpi.format)}
      </div>
      {kpi.hint && <div className="text-[10px] text-neutral-500 mt-1 leading-snug">{kpi.hint}</div>}
      <div className={`absolute bottom-0 left-0 h-[2px] w-0 group-hover:w-full transition-all duration-500 ${tone.text.replace("text-", "bg-")}`} />
    </motion.div>
  );
}

/** Todo indicador mostra número E percentual — em tooltip, rótulo e legenda. */
function pctLabel(pct, mode) {
  if (pct == null) return "";
  return mode === "index" ? `${pct}% da média` : `${String(pct).replace(".", ",")}%`;
}

function ChartTooltip({ active, payload, label, valueFormat, pctMode }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload || {};
  return (
    <div className="bg-[#0d0d0d] border border-white/15 rounded-xl px-3 py-2 shadow-xl" data-testid="chart-tooltip">
      <div className="text-xs font-semibold text-white">{p.name || label}</div>
      <div className="text-[11px] font-mono text-accent-yellow mt-0.5">{fmtFull(p.value, valueFormat)}</div>
      {p.pct != null && <div className="text-[11px] font-mono text-neutral-400">{pctLabel(p.pct, pctMode)}</div>}
    </div>
  );
}

const tooltipStyle = {
  contentStyle: { background: "#111", border: "1px solid rgba(255,255,255,0.12)", borderRadius: 12, fontSize: 12 },
  labelStyle: { color: "#fff", fontWeight: 600 },
  itemStyle: { color: "#D4FF00" },
};

function ChartCard({ chart, i }) {
  const [hidden, setHidden] = useState([]);
  const data = (chart.data || []).filter((d) => !hidden.includes(d.name));
  const toggle = (name) => setHidden((h) => (h.includes(name) ? h.filter((x) => x !== name) : [...h, name]));
  const isWide = chart.type === "area" || chart.type === "cascade" || (chart.data || []).length > 6;

  return (
    <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.05 + i * 0.05 }}
      data-testid={`intel-chart-${chart.id}`}
      data-chart-export={chart.id}
      className={`border border-white/10 rounded-2xl bg-[#141414] p-4 sm:p-5 hover:border-white/20 transition-all ${isWide ? "lg:col-span-2" : ""}`}>
      <div className="mb-3">
        <h3 className="font-display text-base sm:text-lg text-white tracking-tight">{chart.title}</h3>
        {chart.subtitle && <p className="text-[11px] text-neutral-500 mt-0.5">{chart.subtitle}</p>}
      </div>
      {chart.type === "cascade" ? (
        <CascadeChart chart={chart} />
      ) : (
      <div className="h-[260px] sm:h-[290px]">
        <ResponsiveContainer width="100%" height="100%">
          {chart.type === "area" ? (
            <AreaChart data={data} margin={{ top: 4, right: 8, left: -18, bottom: 0 }}>
              <defs>
                <linearGradient id={`g-${chart.id}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#FF5E00" stopOpacity={0.55} />
                  <stop offset="100%" stopColor="#FF5E00" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
              <XAxis dataKey="name" tick={{ fill: "#71717A", fontSize: 10 }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fill: "#71717A", fontSize: 10 }} axisLine={false} tickLine={false} tickFormatter={(v) => fmt(v, chart.valueFormat)} />
              <Tooltip content={<ChartTooltip valueFormat={chart.valueFormat} pctMode={chart.pctMode} />} />
              <Area type="monotone" dataKey="value" stroke="#FF5E00" strokeWidth={2} fill={`url(#g-${chart.id})`} activeDot={{ r: 5, fill: "#D4FF00" }} />
            </AreaChart>
          ) : chart.type === "pie" ? (
            <PieChart>
              <Pie data={data} dataKey="value" nameKey="name" innerRadius="48%" outerRadius="78%" paddingAngle={3} stroke="none"
                label={({ value, pct }) => `${fmt(value, chart.valueFormat)} · ${String(pct ?? "").replace(".", ",")}%`}
                labelLine={{ stroke: "rgba(255,255,255,0.25)" }}>
                {data.map((d, k) => <Cell key={d.name} fill={CHART_COLORS[k % CHART_COLORS.length]} />)}
              </Pie>
              <Tooltip content={<ChartTooltip valueFormat={chart.valueFormat} pctMode={chart.pctMode} />} />
              <Legend verticalAlign="bottom" iconType="circle" wrapperStyle={{ fontSize: 11, color: "#A1A1AA", cursor: "pointer" }}
                formatter={(value) => {
                  const d = (chart.data || []).find((x) => x.name === value);
                  return `${value} — ${fmt(d?.value, chart.valueFormat)} (${String(d?.pct ?? "").replace(".", ",")}%)`;
                }}
                onClick={(e) => toggle(e.value)} />
            </PieChart>
          ) : (
            <BarChart data={data} margin={{ top: 4, right: 8, left: -18, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
              <XAxis dataKey="name" tick={{ fill: "#71717A", fontSize: 10 }} axisLine={false} tickLine={false} interval={0} angle={data.length > 6 ? -25 : 0} textAnchor={data.length > 6 ? "end" : "middle"} height={data.length > 6 ? 56 : 28} />
              <YAxis tick={{ fill: "#71717A", fontSize: 10 }} axisLine={false} tickLine={false} tickFormatter={(v) => fmt(v, chart.valueFormat)} />
              <Tooltip content={<ChartTooltip valueFormat={chart.valueFormat} pctMode={chart.pctMode} />} cursor={{ fill: "rgba(255,255,255,0.04)" }} />
              <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                {data.map((d, k) => <Cell key={d.name} fill={CHART_COLORS[k % CHART_COLORS.length]} />)}
                <LabelList dataKey="value" position="top" fill="#E5E5E5" fontSize={10}
                  formatter={(v) => fmt(v, chart.valueFormat)} />
                <LabelList dataKey="pct" position="insideTop" fill="#0a0a0a" fontSize={9} fontWeight={700}
                  formatter={(v) => (v != null ? `${String(v).replace(".", ",")}%` : "")} />
              </Bar>
            </BarChart>
          )}
        </ResponsiveContainer>
      </div>
      )}
      {hidden.length > 0 && (
        <button onClick={() => setHidden([])} className="text-[10px] text-accent-yellow mt-2 uppercase tracking-widest">Mostrar todos</button>
      )}
    </motion.div>
  );
}

/** Dashboard que se monta sozinho: KPIs e gráficos vêm do perfil das colunas
 *  detectadas nas planilhas ativas. Zero layout fixo. */
export default function DynamicDashboard({ dashboard }) {
  if (!dashboard || dashboard.empty) return null;
  const { kpis = [], charts = [], detected_columns = [], missing_recommended = [] } = dashboard;

  return (
    <div className="space-y-5" data-testid="intel-dashboard">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
        {kpis.map((k, i) => <KpiCard key={`${k.label}-${i}`} kpi={k} i={i} />)}
      </div>

      <div className="border border-white/10 rounded-2xl bg-[#121212] p-4">
        <div className="flex items-center gap-2 mb-2">
          <Columns3 className="w-3.5 h-3.5 text-accent-yellow" />
          <span className="text-[10px] uppercase tracking-widest font-semibold text-neutral-400">
            {detected_columns.length} colunas lidas das planilhas ativas
          </span>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {detected_columns.map((c) => (
            <span key={c.key} data-testid={`intel-col-${c.key}`}
              className="text-[10px] font-mono px-2 py-1 rounded-md bg-white/[0.04] border border-white/10 text-neutral-300">
              {c.label}
              <span className="text-neutral-600 ml-1">· {c.kind === "numeric" ? "número" : c.kind === "date" ? "data" : c.kind === "category" ? "categoria" : "texto"} {c.filled}%</span>
            </span>
          ))}
        </div>
      </div>

      {missing_recommended.length > 0 && (
        <div className="border border-amber-500/30 bg-amber-500/[0.06] rounded-2xl p-4 flex gap-3" data-testid="intel-missing-columns">
          <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
          <div>
            <div className="text-sm font-semibold text-amber-300">Dá pra extrair ainda mais destes dados</div>
            <p className="text-xs text-neutral-300 mt-1">
              Estas colunas não foram encontradas e destravariam novas leituras:{" "}
              <strong className="text-white">{missing_recommended.map((m) => m.col).join(" · ")}</strong>
            </p>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {charts.map((c, i) => <ChartCard key={c.id} chart={c} i={i} />)}
      </div>
    </div>
  );
}
