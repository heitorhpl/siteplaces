import React, { useCallback, useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import { toast } from "sonner";
import {
  LayoutDashboard, Users, Magnet, Footprints, ClipboardList,
  Loader2, Database, Sparkles, UploadCloud, Plug, ArrowRight, Megaphone,
  ContactRound, FileSearch, Building2,
} from "lucide-react";
import { clientApi } from "../lib/api";
import { useClientAuth } from "../lib/auth";
import { useProducts } from "../lib/products";
import ProductSwitcher from "../components/intel/ProductSwitcher";
import SourcePool from "../components/intel/SourcePool";
import DynamicDashboard from "../components/intel/DynamicDashboard";
import InsightsPanel from "../components/intel/InsightsPanel";
import FunnelChart from "../components/intel/FunnelChart";
import FunnelNav, { PurposeCard } from "../components/intel/FunnelNav";
import { fmt, fmtFull, TONES } from "../components/intel/format";

// As 5 etapas do funil, na ordem da conversão (vira o menu em formato de funil).
const FUNNEL = [
  { id: "audiencia", label: "Audiência geral", Icon: Megaphone },
  { id: "contatos", label: "Contatos gerais", Icon: ContactRound },
  { id: "leads", label: "Leads no CRM", Icon: Magnet },
  { id: "visitas", label: "Visitas agendadas", Icon: Footprints },
  { id: "compradores", label: "Compradores", Icon: Users },
];

// Módulos que não pertencem ao funil.
const EXTRA = [
  { id: "pesquisas", label: "Pesquisas externas", Icon: ClipboardList },
];

const ALL_MODULES = [{ id: "geral", label: "Dashboard Geral", Icon: LayoutDashboard }, ...FUNNEL, ...EXTRA];

// Integrações oferecidas por etapa — tudo começa por planilha e fica pronto
// para a conexão direta quando houver credencial.
const CONNECTORS = {
  audiencia: ["Meta Ads", "Google Ads", "TikTok Ads", "Portais (Órulo, ZAP, VivaReal)"],
  contatos: ["Meta Lead Ads", "Formulários do site", "Listas de evento"],
  leads: ["CV CRM", "Facilita", "Salesforce", "Anapro", "ERP UAU", "Sienge"],
  visitas: ["CV CRM", "Facilita", "Agenda do stand"],
  compradores: ["ERP UAU", "Sienge", "Mega", "Planilha do financeiro"],
  pesquisas: ["Brain · quali-quant", "Data Store · quantitativa", "Core · quali + mercado", "Talkie · quali e cultural", "WGSN · tendências", "Pesquisa interna"],
};

export default function Inteligencia() {
  const { user } = useClientAuth();
  const { products, productId, product, select, loading: loadingProducts, reload: reloadProducts } = useProducts();
  const [tab, setTab] = useState("geral");
  const current = ALL_MODULES.find((m) => m.id === tab);
  const [purpose, setPurpose] = useState({});

  const [sources, setSources] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [insightsDoc, setInsightsDoc] = useState(null);
  const [stale, setStale] = useState(false);
  const [guide, setGuide] = useState([]);
  const [overview, setOverview] = useState(null);
  const [counts, setCounts] = useState({});
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [aiLoading, setAiLoading] = useState(false);

  /** A análise profunda roda em segundo plano (o comitê consulta DNA, visão,
   *  documentos e histórico): o POST só enfileira, o GET acompanha. */
  const poll = useCallback(async (url, auto) => {
    for (let i = 0; i < 40; i += 1) {
      await new Promise((r) => setTimeout(r, 6000));
      const data = await clientApi.get(url).then((r) => r.data).catch(() => null);
      if (data?.insights?.length && !data.generating) {
        setInsightsDoc(data);
        setStale(false);
        setAiLoading(false);
        if (!auto) toast.success(`${data.insights.length} insights gerados pelo comitê de inteligência.`);
        return;
      }
      if (data && !data.generating && data.job_error) {
        setAiLoading(false);
        if (!auto) toast.error(data.job_error);
        return;
      }
    }
    setAiLoading(false);
  }, []);

  const runInsights = useCallback(async (module, force = false, auto = false) => {
    setAiLoading(true);
    try {
      await clientApi.post(`/intel/${module}/insights`, { force });
      await poll(`/intel/${module}/insights`, auto);
    } catch (e) {
      setAiLoading(false);
      if (!auto) toast.error(e?.response?.data?.detail || "Não consegui gerar os insights agora.");
    }
  }, [poll]);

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
      setCounts((c) => ({ ...c, [module]: d?.rows || 0 }));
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
      const [{ data }, cross] = await Promise.all([
        clientApi.get("/intel/overview"),
        clientApi.get("/intel/cross-insights").then((r) => r.data).catch(() => null),
      ]);
      setOverview(data);
      setCounts(Object.fromEntries(Object.entries(data.modules || {}).map(([k, v]) => [k, v.rows || 0])));
      const fresh = cross?.insights?.length && !cross.stale;
      setInsightsDoc(cross?.insights?.length ? cross : null);
      setStale(!!cross?.stale);
      if (data?.total_rows && !fresh) {
        setAiLoading(true);
        clientApi.post("/intel/cross-insights", {})
          .then(() => poll("/intel/cross-insights", true))
          .catch(() => setAiLoading(false));
      }
    } catch {
      setOverview(null);
    } finally {
      setLoading(false);
    }
  }, [poll]);

  useEffect(() => {
    clientApi.get("/intel/purpose").then(({ data }) => setPurpose(data.purpose || {})).catch(() => {});
  }, []);

  useEffect(() => {
    if (!productId) return;
    if (tab === "geral") loadOverview();
    else loadModule(tab);
  }, [tab, productId, loadModule, loadOverview]);

  const generateInsights = async (force = false) => {
    if (tab !== "geral") return runInsights(tab, force, false);
    setAiLoading(true);
    try {
      await clientApi.post("/intel/cross-insights", { force });
      await poll("/intel/cross-insights", false);
    } catch (e) {
      setAiLoading(false);
      toast.error(e?.response?.data?.detail || "Não consegui cruzar as etapas agora.");
    }
  };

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

      <ProductSwitcher products={products} productId={productId} onSelect={select}
        onChanged={reloadProducts} loading={loadingProducts} />

      {!loadingProducts && !productId && (
        <div className="border border-dashed border-accent-orange/40 rounded-2xl p-10 text-center" data-testid="intel-no-product">
          <motion.div animate={{ scale: [1, 1.06, 1] }} transition={{ repeat: Infinity, duration: 2.4 }}
            className="w-14 h-14 rounded-2xl bg-accent-orange/10 border border-accent-orange/25 grid place-items-center mx-auto mb-4">
            <Building2 className="w-6 h-6 text-accent-orange" />
          </motion.div>
          <div className="font-display text-lg text-white">Comece definindo o produto</div>
          <p className="text-xs text-neutral-400 mt-1.5 max-w-md mx-auto">
            Cada empreendimento tem o seu funil, o seu pool de arquivos e os seus insights — misturar produtos distorce
            toda a leitura. Crie o primeiro produto acima e a plataforma passa a trabalhar dentro dele.
          </p>
        </div>
      )}

      {/* Menu em formato de funil + módulos fora do funil */}
      {productId && (
      <div className="grid lg:grid-cols-[minmax(0,420px)_1fr] gap-5 items-start">
        <div className="space-y-3">
          <button onClick={() => setTab("geral")} data-testid="inteligencia-tab-geral"
            className={`w-full text-left rounded-lg border px-4 py-3 transition-all flex items-center gap-2.5 ${
              tab === "geral" ? "border-accent-orange bg-accent-orange/15" : "border-white/12 bg-white/[0.03] hover:border-white/35"
            }`}>
            <LayoutDashboard className={`w-4 h-4 ${tab === "geral" ? "text-accent-orange" : "text-neutral-300"}`} />
            <span className="text-xs font-semibold text-white">Dashboard Geral</span>
            <span className="ml-auto text-[10px] uppercase tracking-widest text-neutral-500">cruza tudo</span>
          </button>

          <div>
            <div className="text-[10px] uppercase tracking-widest font-semibold text-neutral-500 mb-2 px-1">Funil — do alcance à assinatura</div>
            <FunnelNav stages={FUNNEL} active={tab} onSelect={setTab} counts={counts} />
          </div>

          <div>
            <div className="text-[10px] uppercase tracking-widest font-semibold text-neutral-500 mb-2 px-1">Fora do funil</div>
            <div className="space-y-1.5">
              {EXTRA.map((m) => (
                <button key={m.id} onClick={() => setTab(m.id)} data-testid={`inteligencia-tab-${m.id}`}
                  className={`w-full text-left rounded-lg border px-4 py-2.5 transition-all flex items-center gap-2.5 ${
                    tab === m.id ? "border-accent-orange bg-accent-orange/15" : counts[m.id] ? "border-white/12 bg-white/[0.03] hover:border-white/35" : "border-dashed border-white/10 hover:border-white/25"
                  }`}>
                  <m.Icon className={`w-4 h-4 ${tab === m.id ? "text-accent-orange" : counts[m.id] ? "text-neutral-300" : "text-neutral-600"}`} />
                  <span className={`text-xs font-semibold ${counts[m.id] ? "text-neutral-200" : "text-neutral-500"}`}>{m.label}</span>
                  {counts[m.id] ? <span className="ml-auto text-[11px] font-mono text-accent-yellow">{counts[m.id].toLocaleString("pt-BR")}</span> : null}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="space-y-5 min-w-0">
          <PurposeCard purpose={purpose[tab]} label={current?.label} />

      {tab === "geral" ? (
        <>
          <OverviewPanel overview={overview} loading={loading} onGoTo={setTab} />
          {overview?.total_rows > 0 && (
            <InsightsPanel
              moduleLabel="Funil completo"
              clientName={user?.company || user?.name}
              dashboard={{ sources: [], kpis: overview?.kpis || [], funnel: overview?.funnel || [] }}
              insightsDoc={insightsDoc}
              loading={aiLoading}
              stale={stale}
              onGenerate={generateInsights}
            />
          )}
        </>
      ) : (
        <>
          <SourcePool module={tab} label={current.label} sources={sources} loading={loading}
            recommended={guide} onChanged={() => { loadModule(tab, true); reloadProducts(); }} />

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

          {CONNECTORS[tab] && (
            <div className="border border-white/10 rounded-2xl bg-[#121212] p-5" data-testid="intel-connectors">
              <div className="flex items-start gap-3">
                <Plug className="w-5 h-5 text-cyan-400 shrink-0 mt-0.5" />
                <div className="flex-1">
                  <div className="text-sm font-semibold text-white">Fontes que esta etapa aceita</div>
                  <p className="text-xs text-neutral-400 mt-0.5 mb-3">
                    Hoje: exporte o relatório da ferramenta e solte no pool acima — a leitura das colunas é automática,
                    reconhecendo os nomes usados por cada plataforma. A conexão direta por API fica pronta para ligar assim
                    que houver credencial da conta.
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {CONNECTORS[tab].map((c) => (
                      <span key={c} className="text-[11px] px-2.5 py-1 rounded-full border border-white/12 text-neutral-300 bg-white/[0.03]">
                        {c} <span className="text-neutral-600">· planilha ou PDF</span>
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}
        </>
      )}
        </div>
      </div>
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
                {k.hint && <div className="text-[10px] text-neutral-500 mt-1 leading-snug">{k.hint}</div>}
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
