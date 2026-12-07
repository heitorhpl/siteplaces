import React, { useCallback, useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { toast } from "sonner";
import {
  ResponsiveContainer, BarChart, Bar, PieChart, Pie, Cell, XAxis, YAxis,
  CartesianGrid, Tooltip, Legend, LabelList,
} from "recharts";
import {
  FileSearch, UploadCloud, Loader2, Download, Trash2, Sparkles, Lightbulb,
  AlertTriangle, HelpCircle, Target, ScanSearch, Quote, ShieldAlert, FileDown,
} from "lucide-react";
import { clientApi } from "../lib/api";
import { useProducts } from "../lib/products";
import ProductSwitcher from "../components/intel/ProductSwitcher";
import { CHART_COLORS } from "../components/intel/format";
import { buildResearchPdf } from "../components/intel/researchPdf";

/**
 * Leitura de Pesquisa — fora do funil. O cliente solta o PDF da pesquisa
 * (Brain, Data Store, Core ou qualquer estudo) e a IA devolve a leitura que o
 * material não fez: conjecturas, contradições, oportunidades escondidas,
 * riscos subestimados e as perguntas que ficaram sem resposta.
 */
export default function LeituraPesquisa() {
  const { products, productId, select, loading: loadingProducts, reload: reloadProducts } = useProducts();
  const [docs, setDocs] = useState([]);
  const [sources, setSources] = useState([]);
  const [source, setSource] = useState("brain");
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [reading, setReading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [exporting, setExporting] = useState(false);
  const inputRef = useRef(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [d, s] = await Promise.all([
        clientApi.get("/research/docs").then((r) => r.data).catch(() => []),
        clientApi.get("/research/sources").then((r) => r.data.sources).catch(() => []),
      ]);
      setDocs(d || []);
      setSources(s || []);
      setSelected((cur) => (d || []).find((x) => x.id === cur?.id) || (d || []).find((x) => x.reading) || (d || [])[0] || null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { if (productId) load(); }, [load, productId]);

  const upload = async (files) => {
    if (!productId) return toast.error("Crie ou escolha o produto antes de enviar a pesquisa.");
    const pdfs = Array.from(files).filter((f) => /\.pdf$/i.test(f.name));
    if (!pdfs.length) return toast.error("Envie o PDF da pesquisa.");
    for (const f of pdfs) {
      const fd = new FormData();
      fd.append("file", f);
      setReading(true);
      try {
        const { data } = await clientApi.post("/research/upload", fd, { headers: { "Content-Type": "multipart/form-data" } });
        toast.success(`${f.name} recebido · lendo o conteúdo…`);
        const { data: read } = await clientApi.post(`/research/${data.id}/read`, { source });
        setSelected(read);
        toast.success("Leitura concluída.");
      } catch (e) {
        toast.error(e?.response?.data?.detail || `Falha ao ler ${f.name}`);
      }
      setReading(false);
    }
    load();
  };

  const reread = async (doc) => {
    setReading(true);
    try {
      const { data } = await clientApi.post(`/research/${doc.id}/read`, { source, force: true });
      setSelected(data);
      toast.success("Nova leitura gerada.");
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Não consegui reler agora.");
    }
    setReading(false);
  };

  const download = async (doc) => {
    const res = await clientApi.get(`/research/${doc.id}/download`, { responseType: "blob" });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = url; a.download = doc.filename; a.click();
    URL.revokeObjectURL(url);
  };

  const remove = async (doc) => {
    await clientApi.delete(`/research/${doc.id}`);
    toast.success("Pesquisa removida.");
    load();
  };

  const r = selected?.reading;

  return (
    <div className="space-y-6" data-testid="cliente-leitura-pesquisa">
      <header>
        <div className="text-[10px] uppercase tracking-widest font-semibold text-accent-orange flex items-center gap-1.5">
          <ScanSearch className="w-3 h-3" /> Leitura de Pesquisa
        </div>
        <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight text-white">
          A leitura que a pesquisa não fez
        </h1>
        <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl leading-relaxed">
          Solte o PDF de uma pesquisa — Brain (quali-quant), Data Store (quantitativa), Core (quali com levantamento de
          mercado), Talkie (quali e cultural), WGSN (tendências) ou estudo interno — e a plataforma devolve mais do que um
          resumo: metodologia e vieses, indicadores virando gráfico, contradições internas, oportunidades escondidas no
          dado, riscos subestimados e as perguntas que o estudo deveria ter feito.
        </p>
      </header>

      <ProductSwitcher products={products} productId={productId} onSelect={select}
        onChanged={reloadProducts} loading={loadingProducts} />

      <section className="border border-white/10 rounded-2xl bg-[#121212] p-5" data-testid="research-upload">
        <div className="flex flex-wrap items-center gap-2 mb-3">
          <span className="text-[10px] uppercase tracking-widest font-semibold text-neutral-400 w-full sm:w-auto">Origem da pesquisa</span>
          {sources.map((s) => (
            <button key={s.id} onClick={() => setSource(s.id)} title={s.hint}
              data-testid={`research-source-${s.id}`}
              className={`text-[11px] font-semibold px-3 py-1.5 rounded-full border transition-colors text-left ${
                source === s.id ? "bg-accent-orange text-black border-accent-orange" : "border-white/15 text-neutral-300 hover:border-white/40"
              }`}>
              {s.label}
              {s.method && <span className={`block text-[9px] font-normal ${source === s.id ? "text-black/70" : "text-neutral-500"}`}>{s.method}</span>}
            </button>
          ))}
        </div>
        {sources.find((s) => s.id === source)?.hint && (
          <p className="text-[11px] text-neutral-500 mb-3 leading-relaxed" data-testid="research-source-hint">
            {sources.find((s) => s.id === source).hint}
          </p>
        )}
        <div
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => { e.preventDefault(); setDragging(false); upload(e.dataTransfer.files); }}
          onClick={() => inputRef.current?.click()}
          data-testid="research-dropzone"
          className={`rounded-xl border-2 border-dashed p-7 text-center cursor-pointer transition-all ${
            dragging ? "border-accent-orange bg-accent-orange/10 scale-[1.01]" : "border-white/15 bg-white/[0.02] hover:border-accent-orange/60"
          }`}>
          <input ref={inputRef} type="file" accept=".pdf" multiple className="hidden"
            onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
          {reading ? <Loader2 className="w-8 h-8 mx-auto mb-2 text-accent-orange animate-spin" /> : <UploadCloud className="w-8 h-8 mx-auto mb-2 text-neutral-500" />}
          <div className="font-display text-base text-white">{reading ? "Lendo a pesquisa inteira…" : "Arraste o PDF da pesquisa aqui"}</div>
          <div className="text-xs text-neutral-400 mt-1">
            {reading ? "Extraindo indicadores, cruzando dados e formulando as conjecturas." : "PDF com texto (não digitalizado) · até 40MB"}
          </div>
        </div>

        {docs.length > 0 && (
          <div className="mt-4 space-y-2">
            {docs.map((d) => (
              <div key={d.id} data-testid={`research-doc-${d.id}`}
                className={`border rounded-xl p-3 flex items-center gap-3 cursor-pointer transition-all ${
                  selected?.id === d.id ? "border-accent-orange/60 bg-accent-orange/[0.06]" : "border-white/10 bg-[#161616] hover:border-white/25"
                }`} onClick={() => setSelected(d)}>
                <FileSearch className="w-4 h-4 text-accent-yellow shrink-0" />
                <div className="min-w-0 flex-1">
                  <div className="text-sm text-white truncate">{d.reading?.title || d.filename}</div>
                  <div className="text-[10px] font-mono text-neutral-500">
                    {Math.round((d.size || 0) / 1024).toLocaleString("pt-BR")} KB · {(d.chars || 0).toLocaleString("pt-BR")} caracteres lidos
                    {d.reading ? " · leitura pronta" : " · aguardando leitura"}
                  </div>
                </div>
                {!d.reading && (
                  <button onClick={(e) => { e.stopPropagation(); reread(d); }} className="text-[11px] font-bold bg-accent-yellow text-black px-3 py-1.5 rounded-full">Ler agora</button>
                )}
                <button onClick={(e) => { e.stopPropagation(); download(d); }} className="p-2 text-neutral-400 hover:text-accent-yellow"><Download className="w-4 h-4" /></button>
                <button onClick={(e) => { e.stopPropagation(); remove(d); }} className="p-2 text-neutral-400 hover:text-rose-400"><Trash2 className="w-4 h-4" /></button>
              </div>
            ))}
          </div>
        )}
      </section>

      {loading && <div className="h-40 rounded-2xl bg-white/[0.04] animate-pulse" />}

      {!loading && !docs.length && (
        <div className="border border-dashed border-white/15 rounded-2xl p-10 text-center" data-testid="research-empty">
          <ScanSearch className="w-7 h-7 text-neutral-600 mx-auto mb-3" />
          <div className="font-display text-lg text-white">Nenhuma pesquisa carregada</div>
          <p className="text-xs text-neutral-400 mt-1.5 max-w-lg mx-auto">
            Pesquisas de demanda e sondagem costumam ficar paradas num PDF. Aqui elas viram leitura estratégica:
            indicadores em gráfico, contradições apontadas e um plano de 30 dias.
          </p>
        </div>
      )}

      {r && (
        <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} className="space-y-5" data-testid="research-reading">
          <section className="border border-white/10 rounded-2xl bg-gradient-to-br from-accent-orange/[0.08] to-transparent p-5 sm:p-6">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="text-[10px] uppercase tracking-widest font-bold text-accent-orange">
                  {r.source_guess || "Pesquisa"} · leitura Places
                </div>
                <h2 className="font-display text-xl sm:text-2xl text-white tracking-tight mt-1">{r.title || selected.filename}</h2>
                <p className="text-sm text-accent-yellow mt-2 max-w-3xl">{r.headline}</p>
                <p className="text-xs text-neutral-300 mt-2 max-w-3xl leading-relaxed">{r.executive_summary}</p>
              </div>
              <div className="flex gap-2">
                <button onClick={() => reread(selected)} disabled={reading}
                  data-testid="research-reread"
                  className="text-[11px] font-semibold px-3 py-2 rounded-full border border-white/15 text-neutral-200 hover:border-accent-orange hover:text-accent-orange flex items-center gap-1.5">
                  {reading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />} Reler
                </button>
                <button onClick={async () => { setExporting(true); try { await buildResearchPdf(r, selected.filename); } finally { setExporting(false); } }}
                  data-testid="research-export-pdf"
                  className="text-[11px] font-bold px-4 py-2 rounded-full bg-gradient-to-r from-accent-orange to-accent-yellow text-black flex items-center gap-1.5">
                  {exporting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <FileDown className="w-3.5 h-3.5" />} PDF da leitura
                </button>
              </div>
            </div>
          </section>

          {r.methodology && (
            <section className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3" data-testid="research-methodology">
              {[["Amostra", r.methodology.sample], ["Período", r.methodology.period], ["Recorte", r.methodology.geography], ["Limitações e vieses", r.methodology.limitations]].map(([k, v]) => (
                <div key={k} className="border border-white/10 rounded-xl p-4 bg-white/[0.02]">
                  <div className="text-[10px] uppercase tracking-widest text-neutral-400 font-semibold">{k}</div>
                  <div className="text-xs text-neutral-200 mt-1 leading-relaxed">{v || "—"}</div>
                </div>
              ))}
            </section>
          )}

          {r.key_numbers?.length > 0 && (
            <section className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3" data-testid="research-numbers">
              {r.key_numbers.map((n, i) => (
                <div key={i} className="border border-white/10 rounded-xl p-4 bg-gradient-to-br from-white/[0.035] to-transparent">
                  <div className="text-[10px] uppercase tracking-widest text-neutral-400 font-semibold">{n.label}</div>
                  <div className="font-display text-2xl font-black text-accent-yellow mt-1">{n.value}</div>
                  <p className="text-[11px] text-neutral-400 mt-1.5 leading-relaxed">{n.reading}</p>
                </div>
              ))}
            </section>
          )}

          {r.charts?.length > 0 && (
            <div className="grid lg:grid-cols-2 gap-4">
              {r.charts.map((c, i) => {
                const total = (c.data || []).reduce((a, d) => a + Number(d.value || 0), 0) || 1;
                const data = (c.data || []).map((d) => ({ ...d, pct: Math.round(1000 * Number(d.value || 0) / total) / 10 }));
                return (
                  <div key={i} className="border border-white/10 rounded-2xl bg-[#141414] p-5" data-chart-export={`research-${i}`} data-testid={`research-chart-${i}`}>
                    <h3 className="font-display text-base text-white mb-3">{c.title}</h3>
                    <div className="h-[260px]">
                      <ResponsiveContainer width="100%" height="100%">
                        {c.type === "pie" ? (
                          <PieChart>
                            <Pie data={data} dataKey="value" nameKey="name" innerRadius="48%" outerRadius="78%" paddingAngle={3} stroke="none"
                              label={({ value, pct }) => (c.unit === "percent" ? `${value}%` : `${value} · ${pct}%`)}>
                              {data.map((d, k) => <Cell key={k} fill={CHART_COLORS[k % CHART_COLORS.length]} />)}
                            </Pie>
                            <Tooltip contentStyle={{ background: "#0d0d0d", border: "1px solid rgba(255,255,255,0.15)", borderRadius: 12, fontSize: 12 }} />
                            <Legend verticalAlign="bottom" iconType="circle" wrapperStyle={{ fontSize: 11, color: "#A1A1AA" }} />
                          </PieChart>
                        ) : (
                          <BarChart data={data} margin={{ top: 18, right: 8, left: -18, bottom: 0 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
                            <XAxis dataKey="name" tick={{ fill: "#71717A", fontSize: 10 }} axisLine={false} tickLine={false} interval={0} angle={data.length > 5 ? -22 : 0} textAnchor={data.length > 5 ? "end" : "middle"} height={data.length > 5 ? 54 : 26} />
                            <YAxis tick={{ fill: "#71717A", fontSize: 10 }} axisLine={false} tickLine={false} />
                            <Tooltip cursor={{ fill: "rgba(255,255,255,0.04)" }} contentStyle={{ background: "#0d0d0d", border: "1px solid rgba(255,255,255,0.15)", borderRadius: 12, fontSize: 12 }} />
                            <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                              {data.map((d, k) => <Cell key={k} fill={CHART_COLORS[k % CHART_COLORS.length]} />)}
                              <LabelList dataKey="value" position="top" fill="#E5E5E5" fontSize={10} formatter={(v) => `${v}${c.unit === "percent" ? "%" : ""}`} />
                              {c.unit !== "percent" && (
                                <LabelList dataKey="pct" position="insideTop" fill="#0a0a0a" fontSize={9} fontWeight={700} formatter={(v) => `${v}%`} />
                              )}
                            </Bar>
                          </BarChart>
                        )}
                      </ResponsiveContainer>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          <Block title="O que a pesquisa afirma" icon={Quote} items={r.stated_findings} tone="neutral" />

          {r.unstated_insights?.length > 0 && (
            <section className="space-y-3" data-testid="research-unstated">
              <div className="text-[10px] uppercase tracking-widest font-bold text-accent-orange flex items-center gap-1.5">
                <Sparkles className="w-3 h-3" /> O que a pesquisa NÃO disse — conjecturas da Places
              </div>
              <div className="grid lg:grid-cols-2 gap-4">
                {r.unstated_insights.map((u, i) => (
                  <article key={i} data-testid={`research-unstated-${i}`}
                    className="border border-accent-orange/30 bg-accent-orange/[0.05] rounded-2xl p-5 space-y-2 hover:border-accent-orange/60 transition-colors">
                    <div className="flex items-start justify-between gap-2">
                      <h4 className="font-display text-base font-bold text-white leading-snug">{u.title}</h4>
                      {u.confidence != null && <span className="text-[10px] font-mono text-neutral-400 shrink-0">{u.confidence}%</span>}
                    </div>
                    <p className="text-xs text-neutral-300 leading-relaxed"><strong className="text-neutral-200">Raciocínio:</strong> {u.reasoning}</p>
                    <div className="bg-black/30 border-l-4 border-accent-yellow p-3 rounded-r-lg">
                      <div className="text-[10px] uppercase tracking-widest font-bold text-accent-yellow mb-1">O que isso muda</div>
                      <p className="text-xs text-neutral-200 leading-relaxed">{u.implication}</p>
                    </div>
                  </article>
                ))}
              </div>
            </section>
          )}

          {r.opportunities?.length > 0 && (
            <section className="grid lg:grid-cols-2 gap-4" data-testid="research-opportunities">
              {r.opportunities.map((o, i) => (
                <div key={i} className="border border-emerald-400/30 bg-emerald-400/[0.05] rounded-2xl p-5">
                  <div className="text-[10px] uppercase tracking-widest font-bold text-emerald-400 flex items-center gap-1.5"><Target className="w-3 h-3" /> Oportunidade</div>
                  <h4 className="font-display text-base text-white mt-1">{o.title}</h4>
                  <p className="text-xs text-neutral-300 mt-1.5 leading-relaxed">{o.action}</p>
                </div>
              ))}
            </section>
          )}

          {r.risks?.length > 0 && (
            <section className="grid lg:grid-cols-2 gap-4" data-testid="research-risks">
              {r.risks.map((x, i) => (
                <div key={i} className="border border-rose-400/30 bg-rose-400/[0.05] rounded-2xl p-5">
                  <div className="text-[10px] uppercase tracking-widest font-bold text-rose-400 flex items-center gap-1.5"><ShieldAlert className="w-3 h-3" /> Risco subestimado</div>
                  <h4 className="font-display text-base text-white mt-1">{x.title}</h4>
                  <p className="text-xs text-neutral-300 mt-1.5 leading-relaxed">{x.mitigation}</p>
                </div>
              ))}
            </section>
          )}

          <Block title="Contradições e dados que não se sustentam" icon={AlertTriangle} items={r.contradictions} tone="amber" />
          <Block title="Perguntas que esta pesquisa deveria ter feito" icon={HelpCircle} items={r.missing_questions} tone="cyan" />

          {r.places_recommendation && (
            <section className="border border-white/10 rounded-2xl bg-[#141414] p-5 sm:p-6" data-testid="research-recommendation">
              <div className="text-[10px] uppercase tracking-widest font-bold text-accent-orange flex items-center gap-1.5">
                <Lightbulb className="w-3 h-3" /> Recomendação Places para os próximos 30 dias
              </div>
              <p className="text-sm text-neutral-200 mt-2 leading-relaxed">{r.places_recommendation}</p>
            </section>
          )}
        </motion.div>
      )}
    </div>
  );
}

function Block({ title, icon: Icon, items, tone }) {
  if (!items?.length) return null;
  const color = tone === "amber" ? "text-amber-400" : tone === "cyan" ? "text-cyan-400" : "text-neutral-400";
  return (
    <section className="border border-white/10 rounded-2xl bg-[#121212] p-5">
      <div className={`text-[10px] uppercase tracking-widest font-bold flex items-center gap-1.5 ${color}`}>
        <Icon className="w-3 h-3" /> {title}
      </div>
      <ul className="mt-2 space-y-1.5">
        {items.map((it, i) => (
          <li key={i} className="text-xs text-neutral-300 flex gap-2 leading-relaxed">
            <span className={color}>→</span> {typeof it === "string" ? it : JSON.stringify(it)}
          </li>
        ))}
      </ul>
    </section>
  );
}
