import React, { useCallback, useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { toast } from "sonner";
import {
  Compass, Sparkles, Loader2, CheckCircle2, AlertTriangle, Target, Megaphone,
  Building2, Eye, ArrowRight, Lightbulb, TrendingUp,
} from "lucide-react";
import { clientApi } from "../lib/api";
import { useProducts } from "../lib/products";
import ProductSwitcher from "../components/intel/ProductSwitcher";

/**
 * Tendências WGSN × dados do cliente. O catálogo traz os perfis de consumidor
 * do futuro por ano; o cruzamento confronta cada tendência com o funil real
 * do produto e devolve alinhamentos, tensões e movimentos de produto, discurso
 * e mídia.
 */
export default function Tendencias() {
  const { products, productId, product, select, loading: loadingProducts, reload: reloadProducts } = useProducts();
  const [years, setYears] = useState([]);
  const [year, setYear] = useState(null);
  const [selected, setSelected] = useState([]);
  const [reading, setReading] = useState(null);
  const [loading, setLoading] = useState(true);
  const [crossing, setCrossing] = useState(false);

  useEffect(() => {
    clientApi.get("/trends/catalog").then(({ data }) => {
      const ys = data.years || [];
      setYears(ys);
      setYear((cur) => cur || ys[0]?.year || null);
    }).catch(() => {}).finally(() => setLoading(false));
  }, []);

  const current = years.find((y) => y.year === year);

  useEffect(() => {
    if (current) setSelected(current.trends.map((t) => t.id));
  }, [current]);

  const loadReadings = useCallback(async () => {
    if (!productId || !year) return;
    try {
      const { data } = await clientApi.get("/trends/readings", { params: { product_id: productId, year } });
      setReading((data || [])[0] || null);
    } catch {
      setReading(null);
    }
  }, [productId, year]);

  useEffect(() => { loadReadings(); }, [loadReadings]);

  const cross = async (force = false) => {
    if (!productId) return toast.error("Escolha o produto antes de cruzar as tendências.");
    if (!selected.length) return toast.error("Selecione ao menos uma tendência.");
    setCrossing(true);
    try {
      const { data } = await clientApi.post("/trends/cross", { year, trends: selected, product_id: productId, force });
      setReading(data);
      toast.success("Cruzamento concluído.");
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Não consegui cruzar as tendências agora.");
    }
    setCrossing(false);
  };

  const r = reading?.reading;

  return (
    <div className="space-y-6" data-testid="cliente-tendencias">
      <header>
        <div className="text-[10px] uppercase tracking-widest font-semibold text-accent-orange flex items-center gap-1.5">
          <Compass className="w-3 h-3" /> Mapeamento de tendências
        </div>
        <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight text-white">
          O comportamento que vem, lido nos seus dados
        </h1>
        <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl leading-relaxed">
          Os perfis de consumidor do futuro da WGSN, ano a ano, contextualizados para o mercado imobiliário — e cruzados
          com o funil real deste produto. A plataforma aponta onde você já está alinhado, onde está em tensão com o que
          vem, e o que mudar em produto, discurso e mídia.
        </p>
      </header>

      <ProductSwitcher products={products} productId={productId} onSelect={select}
        onChanged={reloadProducts} loading={loadingProducts} />

      {loading && <div className="h-40 rounded-2xl bg-white/[0.04] animate-pulse" />}

      {!loading && years.length > 0 && (
        <>
          <div className="flex flex-wrap items-center gap-2" data-testid="trends-years">
            <span className="text-[10px] uppercase tracking-widest font-semibold text-neutral-500">Horizonte</span>
            {years.map((y) => (
              <button key={y.year} onClick={() => setYear(y.year)} data-testid={`trend-year-${y.year}`}
                className={`text-sm font-bold px-4 py-2 rounded-full border transition-all ${
                  y.year === year ? "bg-accent-orange text-black border-accent-orange" : "border-white/15 text-neutral-300 hover:border-accent-orange/60"
                }`}>
                {y.year}
              </button>
            ))}
          </div>

          {current && (
            <section className="border border-white/10 rounded-2xl bg-gradient-to-br from-accent-orange/[0.07] to-transparent p-5 sm:p-6" data-testid="trend-thesis">
              <div className="text-[10px] uppercase tracking-widest font-bold text-accent-orange">{current.source}</div>
              <h2 className="font-display text-xl sm:text-2xl text-white tracking-tight mt-1">{current.thesis}</h2>
              <p className="text-xs text-neutral-300 mt-2 max-w-3xl leading-relaxed">
                <strong className="text-accent-yellow">No imobiliário: </strong>{current.context}
              </p>
            </section>
          )}

          <div className="grid lg:grid-cols-2 gap-4" data-testid="trend-cards">
            {(current?.trends || []).map((t) => {
              const on = selected.includes(t.id);
              return (
                <motion.article key={t.id} layout data-testid={`trend-card-${t.id}`}
                  className={`border rounded-2xl p-5 transition-all ${on ? "border-accent-orange/50 bg-accent-orange/[0.05]" : "border-white/10 bg-[#121212]"}`}>
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <h3 className="font-display text-lg text-white leading-snug">{t.name}</h3>
                      <div className="text-[11px] text-accent-yellow">{t.pt}</div>
                    </div>
                    <button onClick={() => setSelected((s) => (on ? s.filter((x) => x !== t.id) : [...s, t.id]))}
                      data-testid={`trend-toggle-${t.id}`}
                      className={`shrink-0 text-[10px] font-bold uppercase tracking-widest px-2.5 py-1.5 rounded-full border transition-colors ${
                        on ? "bg-accent-orange text-black border-accent-orange" : "border-white/20 text-neutral-400 hover:border-white/50"
                      }`}>
                      {on ? "no cruzamento" : "fora"}
                    </button>
                  </div>
                  <p className="text-xs text-neutral-300 mt-2.5 leading-relaxed">{t.summary}</p>
                  <div className="flex flex-wrap gap-1.5 mt-3">
                    {t.drivers.map((d) => (
                      <span key={d} className="text-[10px] px-2 py-0.5 rounded-full border border-white/12 text-neutral-400">{d}</span>
                    ))}
                  </div>
                  <div className="mt-3 pt-3 border-t border-white/8">
                    <div className="text-[10px] uppercase tracking-widest font-bold text-cyan-400 mb-1.5">O que muda no seu produto</div>
                    <ul className="space-y-1">
                      {t.real_estate.map((x, i) => (
                        <li key={i} className="text-[11px] text-neutral-300 flex gap-1.5 leading-relaxed">
                          <span className="text-cyan-400">→</span> {x}
                        </li>
                      ))}
                    </ul>
                  </div>
                </motion.article>
              );
            })}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <button onClick={() => cross(!!reading)} disabled={crossing || !productId}
              data-testid="trends-cross-btn"
              className="text-xs font-bold bg-gradient-to-r from-accent-orange to-accent-yellow text-black px-5 py-3 rounded-full flex items-center gap-2 disabled:opacity-50">
              {crossing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
              {crossing ? "Cruzando tendências com o seu funil…" : reading ? "Refazer o cruzamento" : "Cruzar com os meus dados"}
            </button>
            {product && <span className="text-[11px] text-neutral-500">produto: <strong className="text-neutral-300">{product.name}</strong></span>}
          </div>
        </>
      )}

      <AnimatePresence>
        {r && (
          <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} className="space-y-5" data-testid="trends-reading">
            <section className="border border-white/10 rounded-2xl bg-[#141414] p-5 sm:p-6">
              <div className="text-[10px] uppercase tracking-widest font-bold text-accent-orange flex items-center gap-1.5">
                <TrendingUp className="w-3 h-3" /> Leitura do cruzamento · {reading.source}
              </div>
              <h2 className="font-display text-xl sm:text-2xl text-white tracking-tight mt-1">{r.headline}</h2>
              <p className="text-xs text-neutral-300 mt-2 leading-relaxed max-w-4xl">{r.market_context}</p>
            </section>

            <div className="grid lg:grid-cols-2 gap-4">
              <Column title="Alinhado com o que vem" icon={CheckCircle2} tone="emerald" testid="trends-alignments"
                items={(r.alignments || []).map((a) => ({ head: a.trend, evidence: a.evidence, body: a.reading, confidence: a.confidence }))} />
              <Column title="Em tensão com o que vem" icon={AlertTriangle} tone="rose" testid="trends-tensions"
                items={(r.tensions || []).map((t) => ({ head: t.trend, evidence: t.evidence, body: t.risk, confidence: t.confidence }))} />
            </div>

            {r.insights?.length > 0 && (
              <section className="space-y-3" data-testid="trends-insights">
                <div className="text-[10px] uppercase tracking-widest font-bold text-accent-orange flex items-center gap-1.5">
                  <Sparkles className="w-3 h-3" /> Insights do cruzamento
                </div>
                <div className="grid lg:grid-cols-2 gap-4">
                  {r.insights.map((ins, i) => (
                    <article key={i} data-testid={`trend-insight-${i}`}
                      className="border border-white/10 bg-[#121212] rounded-2xl p-5 space-y-2 hover:border-accent-orange/50 transition-colors">
                      <div className="flex items-start justify-between gap-2">
                        <h4 className="font-display text-base font-bold text-white leading-snug">{ins.title}</h4>
                        {ins.confidence != null && <span className="text-[10px] font-mono text-neutral-500 shrink-0">{ins.confidence}%</span>}
                      </div>
                      {ins.trend && <div className="text-[10px] uppercase tracking-widest text-accent-yellow font-semibold">{ins.trend}</div>}
                      <p className="text-xs text-neutral-300 leading-relaxed">{ins.body}</p>
                      {ins.tip && (
                        <div className="bg-black/30 border-l-4 border-accent-yellow p-3 rounded-r-lg">
                          <div className="text-[10px] uppercase tracking-widest font-bold text-accent-yellow mb-1">Faça nos próximos 30 dias</div>
                          <p className="text-xs text-neutral-200 leading-relaxed">{ins.tip}</p>
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              </section>
            )}

            <div className="grid lg:grid-cols-3 gap-4">
              <Moves title="Produto" icon={Building2} items={r.product_moves} testid="trends-product-moves" />
              <Moves title="Discurso e peça" icon={Megaphone} items={r.comms_moves} testid="trends-comms-moves" />
              <Moves title="Mídia e canal" icon={Target} items={r.media_moves} testid="trends-media-moves" />
            </div>

            {r.watchlist?.length > 0 && (
              <section className="border border-white/10 rounded-2xl bg-[#121212] p-5" data-testid="trends-watchlist">
                <div className="text-[10px] uppercase tracking-widest font-bold text-cyan-400 flex items-center gap-1.5">
                  <Eye className="w-3 h-3" /> Sinais para monitorar
                </div>
                <ul className="mt-2 space-y-1.5">
                  {r.watchlist.map((w, i) => (
                    <li key={i} className="text-xs text-neutral-300 flex gap-2 leading-relaxed"><span className="text-cyan-400">→</span> {w}</li>
                  ))}
                </ul>
              </section>
            )}

            {r.data_gaps?.length > 0 && (
              <section className="border border-dashed border-white/15 rounded-2xl p-5" data-testid="trends-gaps">
                <div className="text-[10px] uppercase tracking-widest font-bold text-neutral-400 flex items-center gap-1.5">
                  <Lightbulb className="w-3 h-3" /> O que falta nos dados para fechar a leitura
                </div>
                <ul className="mt-2 space-y-1.5">
                  {r.data_gaps.map((g, i) => (
                    <li key={i} className="text-xs text-neutral-400 flex gap-2"><ArrowRight className="w-3 h-3 mt-0.5 shrink-0" /> {g}</li>
                  ))}
                </ul>
              </section>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function Column({ title, icon: Icon, tone, items, testid }) {
  if (!items?.length) return null;
  const color = tone === "emerald" ? "text-emerald-400 border-emerald-400/30 bg-emerald-400/[0.05]" : "text-rose-400 border-rose-400/30 bg-rose-400/[0.05]";
  return (
    <section className={`border rounded-2xl p-5 space-y-3 ${color}`} data-testid={testid}>
      <div className="text-[10px] uppercase tracking-widest font-bold flex items-center gap-1.5">
        <Icon className="w-3 h-3" /> {title}
      </div>
      {items.map((it, i) => (
        <div key={i} className="border-t border-white/8 pt-3 first:border-0 first:pt-0">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-bold text-white">{it.head}</span>
            {it.confidence != null && <span className="text-[10px] font-mono text-neutral-500">{it.confidence}%</span>}
          </div>
          {it.evidence && <div className="text-[11px] font-mono text-accent-yellow mt-0.5">{it.evidence}</div>}
          <p className="text-xs text-neutral-300 mt-1 leading-relaxed">{it.body}</p>
        </div>
      ))}
    </section>
  );
}

function Moves({ title, icon: Icon, items, testid }) {
  if (!items?.length) return null;
  return (
    <section className="border border-white/10 rounded-2xl bg-[#121212] p-5" data-testid={testid}>
      <div className="text-[10px] uppercase tracking-widest font-bold text-accent-orange flex items-center gap-1.5">
        <Icon className="w-3 h-3" /> {title}
      </div>
      <div className="mt-2 space-y-2.5">
        {items.map((m, i) => (
          <div key={i}>
            <div className="text-xs font-semibold text-white">{m.title}</div>
            <p className="text-[11px] text-neutral-400 leading-relaxed mt-0.5">{m.action}</p>
          </div>
        ))}
      </div>
    </section>
  );
}
