import React, { useCallback, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { toast } from "sonner";
import {
  UploadCloud, FileSpreadsheet, Download, Trash2, Loader2, Table2,
  CheckCircle2, CircleSlash, Lightbulb, X, FileDown, Database, FileText,
} from "lucide-react";
import { clientApi, CLIENT_API_BASE } from "../../lib/api";

/**
 * SourcePool — o "campo que mostra sobre quais arquivos as informações se
 * baseiam". Cada cartão é uma fonte: ligar/desligar recalcula o dashboard na
 * hora, e o arquivo original pode ser baixado de volta a qualquer momento.
 */
export default function SourcePool({ module, label, sources, loading, onChanged, recommended = [] }) {
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState([]);
  const [guideOpen, setGuideOpen] = useState(false);
  const inputRef = useRef(null);

  // Fechar o guia com ESC — detalhe de usabilidade esperado num modal.
  React.useEffect(() => {
    if (!guideOpen) return undefined;
    const onKey = (e) => { if (e.key === "Escape") setGuideOpen(false); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [guideOpen]);

  const upload = useCallback(async (files) => {
    const list = Array.from(files).filter((f) => /\.(xlsx|xls|csv|txt|pdf)$/i.test(f.name));
    const rejected = Array.from(files).length - list.length;
    if (rejected) toast.error(`${rejected} arquivo(s) ignorado(s): aceito apenas .xlsx, .xls, .csv ou .pdf`);
    if (!list.length) return;
    setUploading(list.map((f) => f.name));
    for (const f of list) {
      const fd = new FormData();
      fd.append("file", f);
      try {
        const { data } = await clientApi.post(`/intel/${module}/upload`, fd, { headers: { "Content-Type": "multipart/form-data" } });
        toast.success(data.kind === "pdf"
          ? `${f.name} · documento lido (${(data.chars || 0).toLocaleString("pt-BR")} caracteres)`
          : `${f.name} · ${data.rows.toLocaleString("pt-BR")} linhas lidas`);
      } catch (e) {
        toast.error(e?.response?.data?.detail || `Falha ao ler ${f.name}`);
      }
      setUploading((u) => u.filter((n) => n !== f.name));
    }
    setUploading([]);
    onChanged?.();
  }, [module, onChanged]);

  const toggle = async (s) => {
    try {
      await clientApi.patch(`/intel/sources/${s.id}`, { active: !s.active });
      onChanged?.();
    } catch { toast.error("Não consegui alterar esta fonte."); }
  };

  const remove = async (s) => {
    try {
      await clientApi.delete(`/intel/sources/${s.id}`);
      toast.success(`${s.filename} removido do pool`);
      onChanged?.();
    } catch { toast.error("Não consegui remover esta fonte."); }
  };

  const download = async (s) => {
    try {
      const res = await clientApi.get(`/intel/sources/${s.id}/download`, { responseType: "blob" });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url; a.download = s.filename; a.click();
      URL.revokeObjectURL(url);
    } catch { toast.error("Não consegui baixar o arquivo."); }
  };

  const activeCount = sources.filter((s) => s.active).length;
  const activeRows = sources.filter((s) => s.active).reduce((a, s) => a + (s.rows || 0), 0);

  return (
    <section className="border border-white/10 rounded-2xl bg-[#121212] p-5 md:p-6 relative overflow-hidden" data-testid="intel-source-pool">
      <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
        <div>
          <div className="text-[10px] uppercase tracking-widest font-semibold text-accent-orange">Fontes de informação</div>
          <h2 className="font-display text-lg sm:text-xl text-white tracking-tight">Pool de dados · {label}</h2>
          <p className="text-xs text-neutral-400 mt-1">
            {activeCount
              ? <>O dashboard abaixo é calculado a partir de <strong className="text-white">{activeCount} arquivo{activeCount > 1 ? "s" : ""}</strong> · {activeRows.toLocaleString("pt-BR")} linhas. Desligue ou remova um arquivo e tudo recalcula na hora.</>
              : "Nenhum arquivo ativo. Solte uma planilha aqui para o módulo ganhar vida."}
          </p>
        </div>
        <button onClick={() => setGuideOpen(true)} data-testid="btn-colunas-recomendadas"
          className="text-[11px] font-semibold px-3 py-2 rounded-full border border-white/15 text-neutral-300 hover:border-accent-yellow hover:text-accent-yellow transition-colors flex items-center gap-1.5 shrink-0">
          <Lightbulb className="w-3.5 h-3.5" /> Ver colunas recomendadas
        </button>
      </div>

      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); upload(e.dataTransfer.files); }}
        onClick={() => inputRef.current?.click()}
        data-testid="dropzone-planilhas"
        className={`rounded-xl border-2 border-dashed p-6 text-center cursor-pointer transition-all duration-300 ${
          dragging ? "border-accent-orange bg-accent-orange/10 scale-[1.01]" : "border-white/15 bg-white/[0.02] hover:border-accent-orange/60 hover:bg-accent-orange/[0.03]"
        }`}>
        <input ref={inputRef} type="file" multiple accept=".xlsx,.xls,.csv,.txt,.pdf" className="hidden"
          data-testid="input-file-planilhas"
          onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
        <UploadCloud className={`w-8 h-8 mx-auto mb-2 ${dragging ? "text-accent-orange" : "text-neutral-500"}`} />
        <div className="font-display text-base text-white">Arraste planilhas ou PDFs aqui</div>
        <div className="text-xs text-neutral-400 mt-1">
          .xlsx · .xls · .csv viram dashboard · .pdf entra como documento de apoio que a IA lê junto — até 25MB por arquivo.
        </div>
      </div>

      <AnimatePresence>
        {uploading.map((name) => (
          <motion.div key={name} initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
            className="mt-3 flex items-center gap-2 text-xs text-accent-yellow">
            <Loader2 className="w-3.5 h-3.5 animate-spin" /> Lendo cabeçalhos e estruturando <strong>{name}</strong>…
          </motion.div>
        ))}
      </AnimatePresence>

      <div className="mt-4 space-y-2">
        {loading && !sources.length && <div className="h-14 animate-pulse rounded-xl bg-white/[0.04]" />}
        <AnimatePresence initial={false}>
          {sources.map((s) => (
            <motion.div key={s.id} layout initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, height: 0 }}
              data-testid={`intel-source-${s.id}`}
              className={`border rounded-xl p-3 flex items-center gap-3 transition-all ${s.active ? "border-white/10 bg-[#161616]" : "border-white/5 bg-[#101010] opacity-60"}`}>
              <button onClick={() => toggle(s)} title={s.active ? "Desativar esta fonte" : "Ativar esta fonte"}
                data-testid={`intel-source-toggle-${s.id}`}
                className={`shrink-0 w-9 h-5 rounded-full relative transition-colors ${s.active ? "bg-emerald-500" : "bg-neutral-700"}`}>
                <span className={`absolute top-0.5 w-4 h-4 rounded-full bg-white transition-all ${s.active ? "left-4" : "left-0.5"}`} />
              </button>
              {s.kind === "pdf"
                ? <FileText className={`w-4 h-4 shrink-0 ${s.active ? "text-cyan-400" : "text-neutral-500"}`} />
                : <FileSpreadsheet className={`w-4 h-4 shrink-0 ${s.active ? "text-accent-yellow" : "text-neutral-500"}`} />}
              <div className="min-w-0 flex-1">
                <div className="text-sm text-white truncate">{s.filename}</div>
                <div className="text-[10px] font-mono text-neutral-500 flex flex-wrap gap-x-2">
                  {s.kind === "pdf" ? (
                    <><span className="text-cyan-400">documento · lido pela IA</span><span>·</span><span>{(s.chars || 0).toLocaleString("pt-BR")} caracteres</span></>
                  ) : (
                    <>
                      <span>{(s.rows || 0).toLocaleString("pt-BR")} linhas</span>
                      <span>·</span>
                      <span>{(s.columns || []).length} colunas</span>
                    </>
                  )}
                  <span>·</span>
                  <span>{Math.max(1, Math.round((s.size || 0) / 1024)).toLocaleString("pt-BR")} KB</span>
                  {s.uploaded_by?.startsWith("places:") && <><span>·</span><span className="text-accent-orange">enviado pela Places</span></>}
                </div>
              </div>
              <span className={`hidden sm:flex items-center gap-1 text-[10px] uppercase tracking-widest font-semibold ${s.active ? "text-emerald-400" : "text-neutral-500"}`}>
                {s.active ? <><CheckCircle2 className="w-3 h-3" /> alimentando</> : <><CircleSlash className="w-3 h-3" /> fora do cálculo</>}
              </span>
              <button onClick={() => download(s)} title="Baixar o arquivo original"
                data-testid={`intel-source-download-${s.id}`}
                className="shrink-0 p-2 rounded-lg text-neutral-400 hover:text-accent-yellow hover:bg-white/5 transition-colors">
                <Download className="w-4 h-4" />
              </button>
              <button onClick={() => remove(s)} title="Remover do pool"
                data-testid={`intel-source-remove-${s.id}`}
                className="shrink-0 p-2 rounded-lg text-neutral-400 hover:text-rose-400 hover:bg-white/5 transition-colors">
                <Trash2 className="w-4 h-4" />
              </button>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>

      <AnimatePresence>
        {guideOpen && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            className="fixed inset-0 z-[90] bg-black/80 backdrop-blur-sm flex items-end sm:items-center justify-center p-0 sm:p-6"
            onClick={() => setGuideOpen(false)}>
            <motion.div initial={{ y: 40 }} animate={{ y: 0 }} exit={{ y: 40 }} onClick={(e) => e.stopPropagation()}
              data-testid="intel-guide-modal"
              className="bg-[#141414] border border-white/10 rounded-t-2xl sm:rounded-2xl w-full max-w-2xl max-h-[85vh] overflow-auto">
              <div className="sticky top-0 bg-[#141414] border-b border-white/10 px-5 py-4 flex items-center justify-between">
                <div>
                  <div className="text-[10px] uppercase tracking-widest text-accent-orange font-semibold">Guia de colunas</div>
                  <h3 className="font-display text-xl text-white">A plataforma rende mais com estes dados</h3>
                </div>
                <button onClick={() => setGuideOpen(false)} className="p-2 text-neutral-400 hover:text-white"><X className="w-5 h-5" /></button>
              </div>
              <div className="p-5 space-y-3">
                <p className="text-xs text-neutral-400">
                  Não precisa ter tudo — o dashboard se molda ao que existe na sua planilha. Mas cada coluna abaixo
                  desbloqueia uma leitura a mais. Os nomes podem variar (ex: “Valor da Venda”, “valor_venda”, “VGV”):
                  o sistema reconhece sinônimos automaticamente.
                </p>
                {recommended.map((r) => (
                  <div key={r.col} className="border border-white/10 rounded-xl p-3 bg-white/[0.02]">
                    <div className="flex items-center gap-2">
                      <Table2 className="w-3.5 h-3.5 text-accent-yellow shrink-0" />
                      <span className="text-sm font-semibold text-white">{r.col}</span>
                    </div>
                    <p className="text-xs text-neutral-400 mt-1 pl-6">{r.why}</p>
                  </div>
                ))}
                <a href={`${CLIENT_API_BASE}/intel/template/${module}.csv`}
                  data-testid="btn-baixar-modelo"
                  className="inline-flex items-center gap-2 text-xs font-bold bg-gradient-to-r from-accent-orange to-accent-yellow text-black px-4 py-2.5 rounded-full">
                  <FileDown className="w-4 h-4" /> Baixar planilha modelo (.csv)
                </a>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}
