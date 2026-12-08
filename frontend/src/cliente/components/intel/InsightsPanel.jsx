import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { toast } from "sonner";
import {
  Sparkles, Lightbulb, RefreshCw, Loader2, FileDown, AlertCircle,
  TrendingUp, ShieldAlert, Flame, Activity, ChevronDown, Database, Compass,
  TriangleAlert, Target, MessageCircleQuestion, BookOpen, Scale,
} from "lucide-react";
import { buildReportPdf } from "./reportPdf";

const SEVERITY = {
  oportunidade: { label: "Oportunidade", cls: "text-emerald-400 bg-emerald-400/10 border-emerald-400/30", Icon: TrendingUp },
  atencao: { label: "Atenção", cls: "text-amber-400 bg-amber-400/10 border-amber-400/30", Icon: ShieldAlert },
  critico: { label: "Crítico", cls: "text-rose-400 bg-rose-400/10 border-rose-400/30", Icon: Flame },
  tendencia: { label: "Tendência", cls: "text-cyan-400 bg-cyan-400/10 border-cyan-400/30", Icon: Activity },
};

/** Insights + dicas acionáveis geradas pela IA sobre as planilhas ativas. */
const BASIS = { alta: "text-emerald-400", media: "text-accent-yellow", baixa: "text-rose-400" };

export default function InsightsPanel({ moduleLabel, clientName, dashboard, insightsDoc, loading, stale, onGenerate }) {
  const [exporting, setExporting] = useState(false);
  const [open, setOpen] = useState({});
  const insights = insightsDoc?.insights || [];
  const toggle = (i) => setOpen((o) => ({ ...o, [i]: !o[i] }));

  const exportPdf = async () => {
    setExporting(true);
    try {
      await buildReportPdf({
        clientName,
        moduleLabel,
        sources: (dashboard?.sources || []).filter((s) => s.active),
        kpis: dashboard?.kpis || [],
        funnel: dashboard?.funnel || [],
        insights,
        headline: insightsDoc?.headline || "",
        experiments: insightsDoc?.experiments || [],
        dataGaps: insightsDoc?.data_gaps || [],
      });
      toast.success("Relatório executivo gerado.");
    } catch (e) {
      toast.error("Não consegui montar o PDF agora.");
    }
    setExporting(false);
  };

  return (
    <section className="space-y-4" data-testid="intel-insights">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="text-[10px] uppercase tracking-widest font-semibold text-accent-orange flex items-center gap-1.5">
            <Sparkles className="w-3 h-3" /> Análise sintetizada por IA Places
          </div>
          <h2 className="font-display text-xl sm:text-2xl text-white tracking-tight">Inteligência estruturada & recomendações</h2>
          {insightsDoc?.headline && <p className="text-sm text-neutral-300 mt-1 max-w-3xl">{insightsDoc.headline}</p>}
          {insightsDoc?.diagnostico && (
            <p className="text-xs text-neutral-400 mt-2 max-w-3xl leading-relaxed" data-testid="intel-diagnostico">
              {insightsDoc.diagnostico}
            </p>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => onGenerate(true)} disabled={loading}
            data-testid="btn-gerar-insights"
            className="text-[11px] font-semibold px-3.5 py-2.5 rounded-full border border-white/15 text-neutral-200 hover:border-accent-orange hover:text-accent-orange transition-colors flex items-center gap-1.5 disabled:opacity-50">
            {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
            {insights.length ? "Reanalisar" : "Analisar agora"}
          </button>
          {insights.length > 0 && (
            <button onClick={exportPdf} disabled={exporting}
              data-testid="btn-exportar-pdf"
              className="text-[11px] font-bold px-4 py-2.5 rounded-full bg-gradient-to-r from-accent-orange to-accent-yellow text-black flex items-center gap-1.5 shadow-lg disabled:opacity-60">
              {exporting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <FileDown className="w-3.5 h-3.5" />}
              Exportar relatório (PDF)
            </button>
          )}
        </div>
      </div>

      {stale && insights.length > 0 && (
        <div className="border border-amber-500/30 bg-amber-500/[0.07] rounded-xl p-3 flex items-center gap-2 text-xs text-amber-200"
          data-testid="intel-insights-stale">
          <AlertCircle className="w-4 h-4 shrink-0" />
          O pool de arquivos mudou desde esta análise. Clique em <strong>Reanalisar</strong> para atualizar os insights.
        </div>
      )}

      {loading && insights.length > 0 && (
        <div className="flex items-center gap-2 text-xs text-accent-yellow" data-testid="intel-insights-rereading">
          <Loader2 className="w-3.5 h-3.5 animate-spin" /> A IA está relendo os dados com o pool atual…
        </div>
      )}

      {loading && !insights.length && (
        <div className="grid gap-4 lg:grid-cols-2" data-testid="intel-insights-loading">
          <div className="lg:col-span-2 flex items-center gap-2 text-xs text-accent-yellow">
            <Loader2 className="w-3.5 h-3.5 animate-spin" /> Lendo os dados, cruzando colunas e redigindo as recomendações…
          </div>
          {[0, 1, 2, 3].map((i) => <div key={i} className="h-44 rounded-2xl bg-white/[0.04] animate-pulse" />)}
        </div>
      )}

      {!loading && !insights.length && (
        <div className="border border-dashed border-white/15 rounded-2xl p-8 text-center" data-testid="intel-insights-empty">
          <Sparkles className="w-7 h-7 text-neutral-600 mx-auto mb-3" />
          <div className="font-display text-base text-white">Nenhuma leitura disponível ainda</div>
          <p className="text-xs text-neutral-400 mt-1 max-w-md mx-auto">
            A análise roda sozinha sempre que o pool de arquivos muda. Se quiser forçar agora,
            clique em <strong className="text-accent-yellow">Reanalisar</strong>.
          </p>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <AnimatePresence>
          {insights.map((ins, i) => {
            const sev = SEVERITY[ins.severity] || SEVERITY.tendencia;
            const SevIcon = sev.Icon;
            return (
              <motion.article key={`${ins.title}-${i}`} initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.06 }}
                data-testid={`intel-insight-${i}`}
                className="border border-white/10 bg-[#151515] hover:border-accent-orange/50 rounded-2xl p-5 sm:p-6 transition-all duration-300 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <span className={`text-[10px] uppercase tracking-widest font-bold px-2.5 py-1 rounded-full border flex items-center gap-1.5 ${sev.cls}`}>
                    <SevIcon className="w-3 h-3" /> {sev.label}
                  </span>
                  {ins.confidence != null && (
                    <span className="text-[10px] font-mono text-neutral-500">{ins.confidence}% de confiança</span>
                  )}
                </div>
                <h3 className="font-display text-lg font-bold text-white tracking-tight leading-snug">{ins.title}</h3>
                {ins.metric && (
                  <div className="text-[11px] font-mono text-accent-yellow bg-accent-yellow/[0.07] border border-accent-yellow/20 rounded-md px-2.5 py-1.5 inline-block">
                    {ins.metric}
                  </div>
                )}
                <p className="text-xs sm:text-sm text-neutral-300 leading-relaxed">{ins.body}</p>
                {(ins.evidence?.length || ins.context || ins.recommendations?.length) && (
                  <div>
                    <button onClick={() => toggle(i)} data-testid={`intel-insight-${i}-expand`}
                      className="text-[10px] uppercase tracking-widest text-accent-orange flex items-center gap-1">
                      <ChevronDown className={`w-3 h-3 transition-transform ${open[i] ? "rotate-180" : ""}`} />
                      {open[i] ? "recolher análise" : "evidências, contexto e recomendações"}
                    </button>
                    <AnimatePresence initial={false}>
                      {open[i] && (
                        <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }}
                          className="overflow-hidden" data-testid={`intel-insight-${i}-detalhe`}>
                          <div className="pt-3 space-y-2.5 text-[11px] leading-relaxed">
                            {ins.evidence?.length > 0 && (
                              <div>
                                <div className="text-[9px] uppercase tracking-[0.16em] text-neutral-500 flex items-center gap-1"><Database className="w-3 h-3" /> Evidências</div>
                                <ul className="text-neutral-300">{ins.evidence.map((e, k) => <li key={k}>• {e}</li>)}</ul>
                              </div>
                            )}
                            {ins.context && (
                              <div>
                                <div className="text-[9px] uppercase tracking-[0.16em] text-neutral-500 flex items-center gap-1"><Compass className="w-3 h-3" /> Contexto deste empreendimento</div>
                                <p className="text-neutral-300">{ins.context}</p>
                              </div>
                            )}
                            {ins.hypotheses?.length > 0 && (
                              <div>
                                <div className="text-[9px] uppercase tracking-[0.16em] text-neutral-500">Hipóteses a investigar (não comprovadas)</div>
                                <ul className="text-neutral-400">{ins.hypotheses.map((h, k) => <li key={k}>• {h}</li>)}</ul>
                              </div>
                            )}
                            {ins.implications && (
                              <div>
                                <div className="text-[9px] uppercase tracking-[0.16em] text-neutral-500">Implicações para o negócio</div>
                                <p className="text-neutral-300">{ins.implications}</p>
                              </div>
                            )}
                            {ins.risks?.length > 0 && (
                              <div>
                                <div className="text-[9px] uppercase tracking-[0.16em] text-neutral-500 flex items-center gap-1"><TriangleAlert className="w-3 h-3" /> Pontos de atenção</div>
                                <ul className="text-neutral-400">{ins.risks.map((r, k) => <li key={k}>• {r}</li>)}</ul>
                              </div>
                            )}
                            {ins.recommendations?.length > 0 && (
                              <div className="space-y-1.5">
                                <div className="text-[9px] uppercase tracking-[0.16em] text-neutral-500 flex items-center gap-1"><Target className="w-3 h-3" /> Recomendações por área</div>
                                {ins.recommendations.map((r, k) => (
                                  <div key={k} className="border border-white/8 rounded-lg p-2.5">
                                    <span className="text-[9px] uppercase tracking-widest text-accent-yellow">{r.area}</span>
                                    <p className="text-neutral-200">{r.action}</p>
                                    {r.watch && <p className="text-neutral-500 text-[10px] mt-0.5">Acompanhar: {r.watch}</p>}
                                  </div>
                                ))}
                              </div>
                            )}
                            <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-white/5">
                              {ins.basis && (
                                <span className={`text-[9px] uppercase tracking-widest flex items-center gap-1 ${BASIS[ins.basis] || "text-neutral-500"}`}>
                                  <Scale className="w-3 h-3" /> sustentação {ins.basis}
                                </span>
                              )}
                              {(ins.sources || []).map((f, k) => (
                                <span key={k} className="text-[9px] text-neutral-500 border border-white/10 rounded-full px-2 py-0.5">{f}</span>
                              ))}
                            </div>
                            {ins.limitations && <p className="text-[10px] text-neutral-600">Limitação: {ins.limitations}</p>}
                          </div>
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </div>
                )}
                {ins.tip && (
                  <div className="bg-accent-orange/10 border-l-4 border-accent-orange p-3.5 rounded-r-xl flex items-start gap-3">
                    <Lightbulb className="w-4 h-4 text-accent-orange shrink-0 mt-0.5" />
                    <div>
                      <div className="text-[10px] uppercase tracking-widest font-bold text-accent-orange mb-1">Dica acionável Places</div>
                      <p className="text-xs text-neutral-200 leading-relaxed">{ins.tip}</p>
                    </div>
                  </div>
                )}
              </motion.article>
            );
          })}
        </AnimatePresence>
      </div>

      {insightsDoc?.alignment?.length > 0 && (
        <div className="border border-white/10 rounded-2xl bg-[#121212] p-5" data-testid="intel-alinhamento">
          <div className="text-[10px] uppercase tracking-widest font-semibold text-accent-yellow mb-3">Estratégia planejada × resposta do mercado</div>
          <div className="grid gap-3 md:grid-cols-2">
            {insightsDoc.alignment.map((a, i) => (
              <div key={i} className="border border-white/10 rounded-xl p-4 bg-white/[0.02]">
                <p className="text-[11px] text-neutral-400"><strong className="text-neutral-200">Planejado:</strong> {a.planejado}</p>
                <p className="text-[11px] text-neutral-400 mt-1"><strong className="text-neutral-200">Observado:</strong> {a.observado}</p>
                <p className="text-[11px] text-accent-orange/90 mt-1.5">{a.leitura}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {insightsDoc?.research?.length > 0 && (
        <div className="border border-accent-orange/25 rounded-2xl bg-accent-orange/[0.04] p-5" data-testid="intel-pesquisas">
          <div className="text-[10px] uppercase tracking-widest font-semibold text-accent-orange mb-3 flex items-center gap-1.5">
            <MessageCircleQuestion className="w-3.5 h-3.5" /> O que os dados não explicam — pesquisa recomendada
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            {insightsDoc.research.map((r, i) => (
              <div key={i} className="border border-white/10 rounded-xl p-4" data-testid={`intel-pesquisa-${i}`}>
                <div className="text-sm text-white">{r.tema}</div>
                <p className="text-[11px] text-neutral-400 mt-1">Público: {r.publico}</p>
                <p className="text-[11px] text-neutral-400">Modalidade: {r.modalidade}</p>
                {r.retorno && <p className="text-[11px] text-neutral-300 mt-1">Destrava: {r.retorno}</p>}
                <a href="/cliente/demandar/consultoria" className="text-[10px] uppercase tracking-widest text-accent-orange mt-2 inline-block">
                  pedir proposta de pesquisa →
                </a>
              </div>
            ))}
          </div>
        </div>
      )}

      {insightsDoc?.experiments?.length > 0 && (
        <div className="border border-white/10 rounded-2xl bg-[#121212] p-5" data-testid="intel-experiments">
          <div className="text-[10px] uppercase tracking-widest font-semibold text-accent-yellow mb-3">Próximos testes de marketing</div>
          <div className="grid gap-3 md:grid-cols-2">
            {insightsDoc.experiments.map((x, i) => (
              <div key={i} className="border border-white/10 rounded-xl p-4 bg-white/[0.02]">
                <div className="text-sm font-semibold text-white">{x.title}</div>
                {x.hypothesis && <p className="text-[11px] text-neutral-400 mt-1"><strong className="text-neutral-300">Hipótese:</strong> {x.hypothesis}</p>}
                {x.how && <p className="text-[11px] text-neutral-400 mt-1"><strong className="text-neutral-300">Como rodar:</strong> {x.how}</p>}
              </div>
            ))}
          </div>
        </div>
      )}

      {(insightsDoc?.knowledge_sources?.length > 0 || insightsDoc?.documents_used?.length > 0) && (
        <div className="border border-white/10 rounded-2xl bg-[#0f0f0f] p-4" data-testid="intel-conhecimento-usado">
          <div className="text-[10px] uppercase tracking-widest font-semibold text-neutral-400 mb-2 flex items-center gap-1.5">
            <BookOpen className="w-3.5 h-3.5" /> Conhecimento consultado nesta análise
          </div>
          <div className="flex flex-wrap gap-1.5">
            {(insightsDoc.knowledge_sources || []).map((s, i) => (
              <span key={`k${i}`} className="text-[10px] text-neutral-400 border border-white/10 rounded-full px-2.5 py-1">
                {s.nivel}{s.fonte ? ` · ${s.fonte}` : ""}
              </span>
            ))}
            {(insightsDoc.documents_used || []).map((d, i) => (
              <span key={`d${i}`} className="text-[10px] text-neutral-400 border border-accent-yellow/25 rounded-full px-2.5 py-1">
                documento · {d.fonte}
              </span>
            ))}
          </div>
          <div className="text-[10px] text-neutral-600 mt-2">
            {insightsDoc.created_at ? `Análise de ${new Date(insightsDoc.created_at).toLocaleString("pt-BR")}` : ""}
            {insightsDoc.previous_analysis ? ` · leitura anterior em ${insightsDoc.previous_analysis}` : ""}
            {insightsDoc.discarded ? ` · ${insightsDoc.discarded} leitura(s) descartada(s) por falta de evidência` : ""}
          </div>
        </div>
      )}

      {insightsDoc?.data_gaps?.length > 0 && (
        <div className="border border-white/10 rounded-2xl bg-[#121212] p-5" data-testid="intel-data-gaps">
          <div className="text-[10px] uppercase tracking-widest font-semibold text-neutral-400 mb-2">O que elevaria a precisão desta análise</div>
          <ul className="space-y-1.5">
            {insightsDoc.data_gaps.map((g, i) => (
              <li key={i} className="text-xs text-neutral-300 flex gap-2">
                <span className="text-accent-orange">→</span> {g}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
