import React, { useCallback, useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import { toast } from "sonner";
import {
  LayoutDashboard, Users, LifeBuoy, Magnet, Footprints, ClipboardList,
  Loader2, Database, Sparkles, UploadCloud, Plug, ArrowRight,
} from "lucide-react";
import { clientApi } from "../lib/api";
import { useClientAuth } from "../lib/auth";
import SourcePool from "../components/intel/SourcePool";
import DynamicDashboard from "../components/intel/DynamicDashboard";
import InsightsPanel from "../components/intel/InsightsPanel";
import FunnelChart from "../components/intel/FunnelChart";
import { fmt, fmtFull, TONES } from "../components/intel/format";

const MODULES = [
  { id: "geral", label: "Dashboard Geral", Icon: LayoutDashboard, desc: "Visão consolidada: funil leads → visitas → vendas, CPL e CAC." },
  { id: "compradores", label: "Compradores", Icon: Users, desc: "Perfil de quem comprou: renda, idade, origem, tipologia e ticket." },
  { id: "sustentacao", label: "Sustentação", Icon: LifeBuoy, desc: "Chamados pós-venda, SLA, categorias e satisfação." },
  { id: "leads", label: "Leads", Icon: Magnet, desc: "Volume, canais, campanhas, qualificação e custo por lead." },
  { id: "visitas", label: "Visitas", Icon: Footprints, desc: "Fluxo no stand, corretor, conversão e objeções." },
  { id: "pesquisas", label: "Pesquisas externas", Icon: ClipboardList, desc: "Quem visitou e não comprou: motivos, notas e concorrentes." },
];

export default function Inteligencia() {
  const { user } = useClientAuth();
  const [tab, setTab] = useState("geral");
  const current = MODULES.find((m) => m.id === tab);

  const [sources, setSources] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [insightsDoc, setInsightsDoc] = useState(null);
  const [stale, setStale] = useState(false);
  const [guide, setGuide] = useState([]);
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [aiLoading, setAiLoading] = useState(false);

  // Gera (ou regenera) os insights do módulo. `auto` = disparado pela mudança
  // do pool de arquivos, sem clique do usuário.
  const runInsights = useCallback(async (module, force = false, auto = false) => {
    setAiLoading(true);
    try {
      const { data } = await clientApi.post(`/intel/${module}/insights`, { force });
      setInsightsDoc(data);
      setStale(false);
      if (!auto) toast.success(`${(data.insights || []).length} insights gerados.`);
    } catch (e) {
      if (!auto) toast.error(e?.response?.data?.detail || "Não consegui gerar os insights agora.");
    }
    setAiLoading(false);
  }, []);

  /** `soft` mantém o painel atual na tela enquanto recalcula — nada de piscar
   *  esqueleto a cada arquivo que entra ou sai do pool. */
  const loadModule = useCallback(async (module, soft = false) => {
    if (soft) setRefreshing(true); else setLoading(true);
    try {
      const [s, d, g, ins] = await Promise.all([
        clientApi.get(`/intel/${module}/sources`).then((r) => r.data).catch(() => []),
        clientApi.get(`/intel/${module}/dashboard`).then((r) => r.data).catch(() => null),
        clientApi.get(`/intel/guide/${module}`).then((r) => r.data.recommended).catch(() => []),
        clientApi.get(`/intel/${module}/insights`).then((r) => r.data).catch(() => null),
      ]);
      setSources(s || []);
      setDashboard(d);
      setGuide(g || []);
      const fresh = ins?.insights?.length && !ins.stale;
      setInsightsDoc(ins?.insights?.length ? ins : null);
      setStale(!!ins?.stale);
      // Pool mudou (ou é a primeira leitura) → a IA relê sozinha.
      if (d && !d.empty && !fresh) runInsights(module, false, true);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [runInsights]);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await clientApi.get("/intel/overview");
      setOverview(data);
    } catch {
      setOverview(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (tab === "geral") loadOverview();
    else loadModule(tab);
  }, [tab, loadModule, loadOverview]);

  const generateInsights = (force = false) => runInsights(tab, force, false);

  const activeSources = useMemo(() => sources.filter((s) => s.active), [sources]);

  return (
    <div className="space-y-6" data-testid="cliente-inteligencia">
      <header>
        <div className="text-[10px] uppercase tracking-widest font-semibold text-accent-orange flex items-center gap-1.5">
          <Sparkles className="w-3 h-3" /> Inteligência Places
        </div>
        <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight text-white">
          Seus dados viram decisão
        </h1>
        <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl leading-relaxed">
          Suba as planilhas e a plataforma monta o dashboard sozinha, de acordo com as informações que existem nelas.
          Abaixo de cada dashboard, a IA aponta os padrões e entrega dicas prontas pra executar — e você baixa tudo em PDF.
          Os arquivos ficam fixos no pool: entrou ou saiu planilha, o painel e os insights se recalibram sozinhos.
        </p>
      </header>

      {/* Tabs dos módulos */}
      <nav className="flex gap-2 overflow-x-auto pb-1 -mx-1 px-1">
        {MODULES.map((m) => {
          const active = tab === m.id;
          return (
            <button key={m.id} onClick={() => setTab(m.id)}
              data-testid={`inteligencia-tab-${m.id}`}
              className={`shrink-0 text-xs font-semibold px-4 py-2.5 rounded-full border transition-all flex items-center gap-2 ${
                active ? "bg-accent-orange text-black border-accent-orange" : "border-white/12 text-neutral-300 hover:border-white/35 hover:text-white"
              }`}>
              <m.Icon className="w-3.5 h-3.5" /> {m.label}
            </button>
          );
        })}
      </nav>

      <p className="text-[11px] text-neutral-500 -mt-3">{current?.desc}</p>

      {tab === "geral" ? (
        <OverviewPanel overview={overview} loading={loading} onGoTo={setTab} />
      ) : (
        <>
          <SourcePool module={tab} label={current.label} sources={sources} loading={loading}
            recommended={guide} onChanged={() => loadModule(tab, true)} />

          {refreshing && (
            <div className="flex items-center gap-2 text-xs text-accent-yellow" data-testid="intel-refreshing">
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
              Recalibrando o painel com o pool atual de arquivos…
            </div>
          )}

          {loading && (
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {[0, 1, 2, 3].map((i) => <div key={i} className="h-28 rounded-xl bg-white/[0.04] animate-pulse" />)}
            </div>
          )}

          {!loading && (!dashboard || dashboard.empty) && (
            <div className="border border-dashed border-white/15 rounded-2xl p-10 text-center" data-testid="intel-empty-state">
              <motion.div animate={{ scale: [1, 1.06, 1] }} transition={{ repeat: Infinity, duration: 2.4 }}
                className="w-14 h-14 rounded-2xl bg-accent-orange/10 border border-accent-orange/25 grid place-items-center mx-auto mb-4">
                <UploadCloud className="w-6 h-6 text-accent-orange" />
              </motion.div>
              <div className="font-display text-lg text-white">Nenhuma fonte de dados conectada neste módulo</div>
              <p className="text-xs text-neutral-400 mt-1.5 max-w-md mx-auto">
                Arraste uma planilha de {current.label.toLowerCase()} (.xlsx ou .csv) no campo acima.
                O dashboard, os gráficos e os insights aparecem em seguida, moldados ao conteúdo do arquivo.
              </p>
            </div>
          )}

          {!loading && dashboard && !dashboard.empty && (
            <>
              <DynamicDashboard dashboard={dashboard} />
              <InsightsPanel
                moduleLabel={current.label}
                clientName={user?.company || user?.name}
                dashboard={dashboard}
                insightsDoc={insightsDoc}
                loading={aiLoading}
                stale={stale}
                onGenerate={generateInsights}
              />
            </>
          )}

          {(tab === "leads" || tab === "visitas") && (
            <div className="border border-white/10 rounded-2xl bg-[#121212] p-5 flex flex-wrap items-center gap-4" data-testid="intel-ads-integration">
              <Plug className="w-5 h-5 text-cyan-400 shrink-0" />
              <div className="flex-1 min-w-[240px]">
                <div className="text-sm font-semibold text-white">Meta Ads e Google Ads</div>
                <p className="text-xs text-neutral-400 mt-0.5">
                  Por enquanto, exporte o relatório de leads da plataforma de anúncios e solte o arquivo no pool acima —
                  a leitura das colunas de campanha, canal e investimento é automática. A conexão direta por API entra
                  numa próxima etapa.
                </p>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}

function OverviewPanel({ overview, loading, onGoTo }) {
  if (loading) {
    return (
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[0, 1, 2, 3].map((i) => <div key={i} className="h-28 rounded-xl bg-white/[0.04] animate-pulse" />)}
      </div>
    );
  }
  if (!overview || !overview.total_rows) {
    return (
      <div className="border border-dashed border-white/15 rounded-2xl p-10 text-center" data-testid="intel-overview-empty">
        <Database className="w-7 h-7 text-neutral-600 mx-auto mb-3" />
        <div className="font-display text-lg text-white">O Dashboard Geral se monta sozinho</div>
        <p className="text-xs text-neutral-400 mt-1.5 max-w-lg mx-auto">
          Assim que você subir planilhas em qualquer módulo, esta tela consolida tudo: funil leads → visitas → vendas,
          custo por lead, custo por venda e as taxas de conversão entre as etapas.
        </p>
        <button onClick={() => onGoTo("leads")} className="mt-4 text-xs font-bold bg-accent-orange text-black px-4 py-2.5 rounded-full inline-flex items-center gap-1.5">
          Começar pelos leads <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </div>
    );
  }

  const modules = Object.entries(overview.modules || {}).filter(([, m]) => m.rows > 0);

  return (
    <div className="space-y-5" data-testid="intel-overview">
      {overview.kpis?.length > 0 && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
          {overview.kpis.map((k, i) => {
            const tone = TONES[k.tone] || TONES.orange;
            return (
              <div key={`${k.label}-${i}`} data-testid={`intel-overview-kpi-${i}`}
                className="border border-white/10 hover:border-accent-orange/40 rounded-xl p-4 sm:p-5 bg-gradient-to-br from-white/[0.035] to-white/[0.005] transition-all group">
                <div className="text-[10px] uppercase tracking-widest text-neutral-400 font-medium">{k.label}</div>
                <div className={`font-display text-2xl sm:text-3xl font-black tracking-tight mt-1 ${tone.text}`} title={fmtFull(k.value, k.format)}>
                  {fmt(k.value, k.format)}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {overview.funnel?.length > 0 && <FunnelChart stages={overview.funnel} />}

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {modules.map(([id, m]) => (
          <button key={id} onClick={() => onGoTo(id)} data-testid={`intel-overview-module-${id}`}
            className="text-left border border-white/10 rounded-2xl bg-[#141414] p-5 hover:border-accent-orange/50 transition-all group">
            <div className="flex items-center justify-between">
              <span className="text-[10px] uppercase tracking-widest font-semibold text-accent-orange">{m.label}</span>
              <ArrowRight className="w-3.5 h-3.5 text-neutral-500 group-hover:text-accent-orange transition-colors" />
            </div>
            <div className="font-display text-2xl text-white mt-2">{m.rows.toLocaleString("pt-BR")}</div>
            <div className="text-[11px] text-neutral-500">registros · {m.sources} arquivo{m.sources > 1 ? "s" : ""} ativo{m.sources > 1 ? "s" : ""}</div>
            {m.kpis?.slice(1, 3).map((k) => (
              <div key={k.label} className="flex items-center justify-between text-[11px] mt-2 pt-2 border-t border-white/5">
                <span className="text-neutral-400">{k.label}</span>
                <span className="font-mono text-white">{fmt(k.value, k.format)}</span>
              </div>
            ))}
          </button>
        ))}
      </div>
    </div>
  );
}
