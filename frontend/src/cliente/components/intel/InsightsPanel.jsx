import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { toast } from "sonner";
import {
  Sparkles, Lightbulb, RefreshCw, Loader2, FileDown, AlertCircle,
  TrendingUp, ShieldAlert, Flame, Activity,
} from "lucide-react";
import { buildReportPdf } from "./reportPdf";

const SEVERITY = {
  oportunidade: { label: "Oportunidade", cls: "text-emerald-400 bg-emerald-400/10 border-emerald-400/30", Icon: TrendingUp },
  atencao: { label: "Atenção", cls: "text-amber-400 bg-amber-400/10 border-amber-400/30", Icon: ShieldAlert },
  critico: { label: "Crítico", cls: "text-rose-400 bg-rose-400/10 border-rose-400/30", Icon: Flame },
  tendencia: { label: "Tendência", cls: "text-cyan-400 bg-cyan-400/10 border-cyan-400/30", Icon: Activity },
};

/** Insights + dicas acionáveis geradas pela IA sobre as planilhas ativas. */
export default function InsightsPanel({ moduleLabel, clientName, dashboard, insightsDoc, loading, stale, onGenerate }) {
  const [exporting, setExporting] = useState(false);
  const insights = insightsDoc?.insights || [];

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
