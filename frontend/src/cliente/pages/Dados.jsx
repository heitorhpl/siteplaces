import React, { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import {
  Database, UploadCloud, Loader2, Plus, Trash2, Save, Plug, CheckCircle2, Table2,
} from "lucide-react";
import { clientApi } from "../lib/api";
import ScopeFilter from "../components/ScopeFilter";

const SEL = "w-full bg-black/40 border border-white/12 rounded-lg px-3 py-2.5 text-sm text-white focus:border-accent-orange outline-none";
const fmt = (n) => new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 }).format(n || 0);

const INTEGRATIONS = [
  { id: "meta_ads", label: "Meta Ads", note: "investimento, impressões, cliques e leads por campanha" },
  { id: "google_ads", label: "Google Ads", note: "investimento, cliques e conversões" },
  { id: "ga4", label: "Google Analytics 4", note: "sessões, origem e conversões do site" },
  { id: "crm", label: "CRM", note: "leads, visitas, propostas e vendas" },
  { id: "erp", label: "ERP", note: "faturamento, recebimentos e distratos" },
  { id: "sheets", label: "Google Sheets", note: "planilha viva sincronizada" },
];

/** Dados & Integrações: a base que alimenta todos os painéis. */
export default function Dados() {
  const [scope, setScope] = useState({ product_id: "", contract_id: "", campaign_id: "", frm: "", to: "" });
  const [catalog, setCatalog] = useState(null);
  const [facts, setFacts] = useState([]);
  const [cfg, setCfg] = useState({});
  const [entry, setEntry] = useState({ metric: "investimento_midia", period: "", kind: "realizado", value: "" });
  const [imp, setImp] = useState(null);
  const [busy, setBusy] = useState(false);
  const inputRef = useRef(null);

  useEffect(() => { clientApi.get("/bi/catalog").then(({ data }) => setCatalog(data)); }, []);

  const load = useCallback(() => {
    const p = { product_id: scope.product_id, contract_id: scope.contract_id, campaign_id: scope.campaign_id };
    clientApi.get("/bi/facts", { params: p }).then(({ data }) => setFacts(data.facts || []));
    clientApi.get("/bi/overview", { params: p }).then(({ data }) => setCfg(data.config || {}));
  }, [scope.product_id, scope.contract_id, scope.campaign_id]);

  useEffect(() => { load(); }, [load]);

  const scopeKeys = () => ({ product_id: scope.product_id, contract_id: scope.contract_id, campaign_id: scope.campaign_id });

  const saveFact = async () => {
    if (!entry.value) return toast.error("Informe o valor.");
    await clientApi.post("/bi/facts", { ...entry, ...scopeKeys(), source: "manual" });
    toast.success("Lançamento salvo — os indicadores já recalculam.");
    setEntry({ ...entry, value: "" });
    load();
  };

  const saveCfg = async () => {
    await clientApi.put("/bi/config", { ...scopeKeys(), values: cfg });
    toast.success("Parâmetros salvos.");
    load();
  };

  const preview = async (files) => {
    const file = Array.from(files || [])[0];
    if (!file) return;
    setBusy(true);
    const fd = new FormData();
    fd.append("file", file);
    try {
      const { data } = await clientApi.post("/bi/import/preview", fd, { headers: { "Content-Type": "multipart/form-data" } });
      const periodCol = (data.columns.find((c) => c.is_period) || {}).column || "";
      setImp({ ...data, filename: file.name, period_column: periodCol,
        mapping: Object.fromEntries(data.columns.filter((c) => c.metric).map((c) => [c.column, c.metric])) });
      toast.success(`${data.rows} linhas lidas. Confira o de-para antes de consolidar.`);
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Não consegui ler a planilha.");
    }
    setBusy(false);
  };

  const commit = async () => {
    setBusy(true);
    try {
      const { data } = await clientApi.post("/bi/import/commit", {
        token: imp.token, mapping: imp.mapping, period_column: imp.period_column,
        kind: "realizado", ...scopeKeys(),
      });
      toast.success(`${data.facts} indicador(es) consolidado(s) a partir da planilha.`);
      setImp(null);
      load();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Falha ao consolidar.");
    }
    setBusy(false);
  };

  const label = (k) => (catalog?.inputs || []).find((m) => m.key === k)?.label || k;

  return (
    <div className="space-y-6" data-testid="cliente-dados">
      <header>
        <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-accent-orange flex items-center gap-1.5">
          <Database className="w-3 h-3" /> Base da operação
        </div>
        <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight">Dados & Integrações</h1>
        <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl">
          O que você cadastra aqui alimenta todos os painéis. Pode começar por planilha ou lançamento manual e migrar
          para integração depois, sem perder histórico.
        </p>
      </header>

      <ScopeFilter value={scope} onChange={setScope} testid="dados" />

      {/* parâmetros do escopo */}
      <section className="rounded-2xl border border-white/10 bg-[#131313] p-5" data-testid="dados-config">
        <div className="text-xs uppercase tracking-[0.18em] font-bold text-neutral-300 mb-1">Parâmetros e metas deste escopo</div>
        <p className="text-[11px] text-neutral-500 mb-3">VGV potencial, estoque e metas destravam VSO, percentual de comercialização e leitura de meta.</p>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {(catalog?.config_fields || []).map((f) => (
            <label key={f.key} className="block">
              <span className="text-[9px] uppercase tracking-[0.16em] text-neutral-500">{f.label}</span>
              <input value={cfg[f.key] ?? ""} onChange={(e) => setCfg({ ...cfg, [f.key]: e.target.value })}
                data-testid={`dados-cfg-${f.key}`} placeholder={f.unit === "BRL" ? "R$" : ""} className={SEL} />
            </label>
          ))}
        </div>
        <button onClick={saveCfg} data-testid="dados-cfg-salvar"
          className="mt-3 text-[11px] font-bold bg-accent-orange text-black px-5 py-2.5 rounded-full flex items-center gap-1.5">
          <Save className="w-3.5 h-3.5" /> Salvar parâmetros
        </button>
      </section>

      {/* lançamento manual */}
      <section className="rounded-2xl border border-white/10 bg-[#131313] p-5" data-testid="dados-lancamento">
        <div className="text-xs uppercase tracking-[0.18em] font-bold text-neutral-300 mb-3">Lançar um número</div>
        <div className="grid sm:grid-cols-4 gap-3">
          <label className="block sm:col-span-2">
            <span className="text-[9px] uppercase tracking-[0.16em] text-neutral-500">Indicador</span>
            <select value={entry.metric} onChange={(e) => setEntry({ ...entry, metric: e.target.value })} data-testid="dados-metrica" className={SEL}>
              {(catalog?.inputs || []).map((m) => <option key={m.key} value={m.key}>{m.group} · {m.label}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="text-[9px] uppercase tracking-[0.16em] text-neutral-500">Mês de competência</span>
            <input type="month" value={entry.period} onChange={(e) => setEntry({ ...entry, period: e.target.value })} data-testid="dados-periodo" className={SEL} />
          </label>
          <label className="block">
            <span className="text-[9px] uppercase tracking-[0.16em] text-neutral-500">Natureza</span>
            <select value={entry.kind} onChange={(e) => setEntry({ ...entry, kind: e.target.value })} data-testid="dados-natureza" className={SEL}>
              <option value="realizado">Realizado</option>
              <option value="planejado">Planejado</option>
              <option value="projetado">Projetado</option>
            </select>
          </label>
          <label className="block sm:col-span-2">
            <span className="text-[9px] uppercase tracking-[0.16em] text-neutral-500">Valor</span>
            <input value={entry.value} onChange={(e) => setEntry({ ...entry, value: e.target.value })} data-testid="dados-valor"
              placeholder="ex: 18500,00" className={SEL} />
          </label>
          <div className="flex items-end">
            <button onClick={saveFact} data-testid="dados-salvar-fato"
              className="text-[11px] font-bold bg-gradient-to-r from-accent-orange to-accent-yellow text-black px-5 py-2.5 rounded-full flex items-center gap-1.5">
              <Plus className="w-3.5 h-3.5" /> Lançar
            </button>
          </div>
        </div>

        <div className="mt-4 space-y-1.5 max-h-64 overflow-auto" data-testid="dados-fatos">
          {facts.map((f) => (
            <div key={f.id} className="flex items-center gap-2 text-xs border border-white/8 rounded-lg px-3 py-2">
              <span className="flex-1 text-neutral-300 truncate">{label(f.metric)}</span>
              <span className="text-[10px] text-neutral-500">{f.period || "sem mês"}</span>
              <span className="text-[9px] uppercase tracking-widest text-neutral-500 border border-white/10 rounded-full px-2 py-0.5">{f.kind}</span>
              <span className="text-[9px] uppercase tracking-widest text-accent-yellow/80">{f.source}</span>
              {f.source_ref && (
                <span className="text-[9px] uppercase tracking-widest text-neutral-600 border border-white/10 rounded-full px-2 py-0.5">{f.source_ref}</span>
              )}
              <span className="font-mono text-neutral-300 w-24 text-right">{fmt(f.value)}</span>
              <button onClick={async () => { await clientApi.delete(`/bi/facts/${f.id}`); load(); }}
                data-testid={`dados-remover-${f.id}`} className="text-neutral-500 hover:text-rose-400"><Trash2 className="w-3.5 h-3.5" /></button>
            </div>
          ))}
          {!facts.length && <div className="text-[11px] text-neutral-600">Nenhum lançamento neste escopo ainda.</div>}
        </div>
      </section>

      {/* importação de planilha com de-para */}
      <section className="rounded-2xl border border-white/10 bg-[#131313] p-5" data-testid="dados-import">
        <div className="text-xs uppercase tracking-[0.18em] font-bold text-neutral-300 mb-1">Importar planilha</div>
        <p className="text-[11px] text-neutral-500 mb-3">
          Excel ou CSV com qualquer nomenclatura: a plataforma sugere o de-para e você confirma antes de consolidar.
        </p>
        {!imp ? (
          <div onClick={() => inputRef.current?.click()} data-testid="dados-dropzone"
            onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); preview(e.dataTransfer.files); }}
            className="rounded-2xl border-2 border-dashed border-white/15 hover:border-accent-orange/60 p-7 text-center cursor-pointer transition-colors">
            <input ref={inputRef} type="file" accept=".csv,.xlsx,.xls" className="hidden"
              onChange={(e) => { preview(e.target.files); e.target.value = ""; }} />
            {busy ? <Loader2 className="w-7 h-7 mx-auto text-accent-orange animate-spin" /> : <UploadCloud className="w-7 h-7 mx-auto text-neutral-500" />}
            <div className="font-display text-base mt-2 text-white">Arraste a planilha</div>
            <div className="text-[11px] text-neutral-500">.xlsx, .xls ou .csv</div>
          </div>
        ) : (
          <div data-testid="dados-mapeamento">
            <div className="flex items-center gap-2 text-xs text-neutral-300 mb-3">
              <Table2 className="w-4 h-4 text-accent-yellow" /> {imp.filename} · {imp.rows} linhas
            </div>
            <label className="block max-w-xs mb-3">
              <span className="text-[9px] uppercase tracking-[0.16em] text-neutral-500">Coluna de mês / competência</span>
              <select value={imp.period_column} onChange={(e) => setImp({ ...imp, period_column: e.target.value })}
                data-testid="dados-coluna-periodo" className={SEL}>
                <option value="">sem coluna de período (consolida tudo)</option>
                {imp.columns.map((c) => <option key={c.column} value={c.column}>{c.column}</option>)}
              </select>
            </label>
            <div className="space-y-1.5 max-h-72 overflow-auto">
              {imp.columns.map((c) => (
                <div key={c.column} className="grid sm:grid-cols-3 gap-2 items-center border border-white/8 rounded-lg px-3 py-2">
                  <div className="min-w-0">
                    <div className="text-xs text-white truncate">{c.column}</div>
                    <div className="text-[10px] text-neutral-600 truncate">ex: {c.sample.join(" · ")}</div>
                  </div>
                  <div className="sm:col-span-2">
                    <select value={imp.mapping[c.column] || ""} data-testid={`dados-map-${c.column}`}
                      onChange={(e) => setImp({ ...imp, mapping: { ...imp.mapping, [c.column]: e.target.value } })}
                      className="w-full bg-black/40 border border-white/12 rounded-lg px-2.5 py-1.5 text-xs text-white">
                      <option value="">— ignorar esta coluna —</option>
                      {(catalog?.inputs || []).map((m) => <option key={m.key} value={m.key}>{m.label}</option>)}
                    </select>
                  </div>
                </div>
              ))}
            </div>
            <div className="flex gap-2 mt-3">
              <button onClick={commit} disabled={busy} data-testid="dados-consolidar"
                className="text-[11px] font-bold bg-gradient-to-r from-accent-orange to-accent-yellow text-black px-5 py-2.5 rounded-full flex items-center gap-1.5">
                {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <CheckCircle2 className="w-3.5 h-3.5" />} Consolidar na base
              </button>
              <button onClick={() => setImp(null)} className="text-[11px] font-bold border border-white/20 px-5 py-2.5 rounded-full">Cancelar</button>
            </div>
          </div>
        )}
      </section>

      {/* integrações */}
      <section className="rounded-2xl border border-white/10 bg-[#131313] p-5" data-testid="dados-integracoes">
        <div className="text-xs uppercase tracking-[0.18em] font-bold text-neutral-300 mb-1">Integrações automáticas</div>
        <p className="text-[11px] text-neutral-500 mb-3">
          Cada conexão depende de autorização externa e é configurada pela Places. Enquanto não estiver conectada, a
          mesma informação pode entrar por planilha ou lançamento — sem perder o histórico.
        </p>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
          {INTEGRATIONS.map((i) => (
            <div key={i.id} className="border border-white/8 rounded-xl px-4 py-3" data-testid={`dados-integracao-${i.id}`}>
              <div className="flex items-center gap-2">
                <Plug className="w-3.5 h-3.5 text-neutral-500" />
                <span className="text-sm text-white flex-1">{i.label}</span>
                <span className="text-[9px] uppercase tracking-widest text-neutral-500 border border-white/12 rounded-full px-2 py-0.5">
                  não conectada
                </span>
              </div>
              <div className="text-[10px] text-neutral-600 mt-1">{i.note}</div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
