import React, { useCallback, useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  FileDown, CheckCircle2, Clock, Plug, ExternalLink, ListChecks,
} from "lucide-react";
import { clientApi } from "../lib/api";
import { useProducts } from "../lib/products";
import ProductSwitcher from "../components/intel/ProductSwitcher";
import { exportDeliveriesPdf } from "../lib/deliveriesPdf";

/** Relatório de Entregas — entregue + em andamento, a partir do ClickUp. */
export default function RelatorioEntregas() {
  const { products, productId, select, loading: loadingProducts, reload } = useProducts();
  const [report, setReport] = useState(null);
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    if (!productId) return;
    setLoading(true);
    try {
      const [r, s] = await Promise.all([
        clientApi.get("/deliveries/report", { params: { product_id: productId } }),
        clientApi.get("/clickup/status", { params: { product_id: productId } }),
      ]);
      setReport(r.data);
      setStatus(s.data);
    } catch {
      setReport(null);
    } finally {
      setLoading(false);
    }
  }, [productId]);

  useEffect(() => { load(); }, [load]);

  return (
    <div className="space-y-6" data-testid="cliente-relatorio-entregas">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="text-[10px] uppercase tracking-widest font-semibold text-accent-orange flex items-center gap-1.5">
            <ListChecks className="w-3 h-3" /> Entregas
          </div>
          <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight text-white">Relatório de Entregas</h1>
          <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl">
            Tudo que a Places já entregou e o que está em produção agora, direto das listas de operação — com exportação em PDF.
          </p>
        </div>
        <button onClick={() => report && exportDeliveriesPdf(report)} disabled={!report}
          data-testid="relatorio-exportar-pdf"
          className="text-xs font-bold bg-gradient-to-r from-accent-orange to-accent-yellow text-black px-5 py-3 rounded-full flex items-center gap-2 disabled:opacity-40">
          <FileDown className="w-4 h-4" /> Exportar PDF
        </button>
      </header>

      <ProductSwitcher products={products} productId={productId} onSelect={select} onChanged={reload} loading={loadingProducts} />

      {status && (
        <div data-testid="clickup-status"
          className={`border rounded-2xl p-4 flex items-start gap-3 ${status.connected ? "border-emerald-400/35 bg-emerald-400/[0.06]" : "border-accent-yellow/35 bg-accent-yellow/[0.05]"}`}>
          <Plug className={`w-4 h-4 shrink-0 mt-0.5 ${status.connected ? "text-emerald-400" : "text-accent-yellow"}`} />
          <div className="text-xs text-neutral-300 leading-relaxed">
            {status.message}
            {!status.connected && <div className="text-[11px] text-neutral-500 mt-1">Os números abaixo são de DEMONSTRAÇÃO.</div>}
          </div>
        </div>
      )}

      {loading && <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">{[0, 1, 2, 3].map((i) => <div key={i} className="h-24 rounded-2xl bg-white/[0.04] animate-pulse" />)}</div>}

      {!loading && report && (
        <>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3" data-testid="relatorio-kpis">
            {report.kpis.map((k, i) => (
              <motion.div key={k.label} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}
                className="border border-white/10 rounded-2xl bg-[#121212] p-4">
                <div className="text-[10px] uppercase tracking-widest font-semibold text-neutral-500">{k.label}</div>
                <div className="font-display text-3xl font-black text-white tracking-tight mt-1">{k.value}</div>
                {k.hint && <div className="text-[10px] text-neutral-500 mt-1 leading-snug">{k.hint}</div>}
              </motion.div>
            ))}
          </div>

          <section className="border border-white/10 rounded-2xl bg-[#121212] p-5" data-testid="relatorio-frentes">
            <div className="text-[10px] uppercase tracking-widest font-bold text-accent-orange mb-3">Por frente de trabalho</div>
            <div className="space-y-2">
              {report.by_front.map((f) => (
                <div key={f.name}>
                  <div className="flex items-center justify-between text-xs mb-1">
                    <span className="text-white">{f.name}</span>
                    <span className="font-mono text-neutral-400">
                      {f.value} · {String(f.pct).replace(".", ",")}%
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-white/8 overflow-hidden flex">
                    <div className="h-full bg-emerald-400" style={{ width: `${(100 * f.entregue) / f.value}%` }} title={`${f.entregue} entregue(s)`} />
                    <div className="h-full bg-accent-yellow" style={{ width: `${(100 * f.em_andamento) / f.value}%` }} title={`${f.em_andamento} em produção`} />
                    <div className="h-full bg-white/20" style={{ width: `${(100 * f.pendente) / f.value}%` }} title={`${f.pendente} na fila`} />
                  </div>
                </div>
              ))}
            </div>
            <div className="flex gap-4 mt-3 text-[10px] text-neutral-500">
              <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-emerald-400" /> entregue</span>
              <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-accent-yellow" /> em produção</span>
              <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-white/20" /> na fila</span>
            </div>
          </section>

          <div className="grid lg:grid-cols-2 gap-4">
            <TaskList title="Já entregue" icon={CheckCircle2} tone="emerald" tasks={report.delivered} dateKey="closed_at" testid="relatorio-entregues" />
            <TaskList title="Em produção agora" icon={Clock} tone="yellow" tasks={report.in_progress} dateKey="due_at" testid="relatorio-andamento" />
          </div>
        </>
      )}
    </div>
  );
}

function TaskList({ title, icon: Icon, tone, tasks, dateKey, testid }) {
  const color = tone === "emerald" ? "text-emerald-400" : "text-accent-yellow";
  return (
    <section className="border border-white/10 rounded-2xl bg-[#121212] p-5" data-testid={testid}>
      <div className={`text-[10px] uppercase tracking-widest font-bold ${color} flex items-center gap-1.5 mb-3`}>
        <Icon className="w-3 h-3" /> {title} <span className="text-neutral-600">· {tasks.length}</span>
      </div>
      <div className="space-y-2 max-h-[360px] overflow-y-auto pr-1">
        {tasks.map((t, i) => (
          <div key={i} className="border-b border-white/6 pb-2 last:border-0 flex items-start gap-2">
            <div className="min-w-0 flex-1">
              <div className="text-xs text-white leading-snug">{t.name}</div>
              <div className="text-[10px] font-mono text-neutral-500">
                {t.front} · {t.assignee}
                {t[dateKey] ? ` · ${new Date(`${t[dateKey]}T12:00:00`).toLocaleDateString("pt-BR")}` : " · data a definir"}
              </div>
            </div>
            {t.url && (
              <a href={t.url} target="_blank" rel="noopener noreferrer" className="p-1 text-neutral-500 hover:text-accent-orange">
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
            )}
          </div>
        ))}
        {!tasks.length && <div className="text-xs text-neutral-500 py-4 text-center">Nada por aqui ainda.</div>}
      </div>
    </section>
  );
}
