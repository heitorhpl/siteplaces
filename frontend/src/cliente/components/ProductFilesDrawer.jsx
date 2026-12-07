import React, { useCallback, useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { toast } from "sonner";
import {
  FolderOpen, UploadCloud, Loader2, Trash2, FileText, X, ExternalLink, Boxes,
} from "lucide-react";
import { clientApi } from "../lib/api";
import { openInline } from "../lib/files";

/** Repositório de arquivos do produto: projeto, memorial, tabela, plantas. */
export default function ProductFilesDrawer({ product, onClose }) {
  const [files, setFiles] = useState(null);
  const [types, setTypes] = useState([]);
  const [docType, setDocType] = useState("Projeto arquitetônico");
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef(null);

  const load = useCallback(() => {
    clientApi.get(`/product-files/${product.id}`).then(({ data }) => {
      setFiles(data.files || []);
      setTypes(data.types || []);
    }).catch(() => setFiles([]));
  }, [product.id]);

  useEffect(() => { load(); }, [load]);

  const upload = async (list) => {
    const chosen = Array.from(list || []);
    if (!chosen.length) return;
    setBusy(true);
    let ok = 0;
    for (const file of chosen) {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("doc_type", docType);
      fd.append("title", file.name.replace(/\.[^.]+$/, ""));
      try {
        await clientApi.post(`/product-files/${product.id}`, fd, { headers: { "Content-Type": "multipart/form-data" } });
        ok += 1;
      } catch (e) {
        toast.error(e?.response?.data?.detail || `Falha ao enviar ${file.name}`);
      }
    }
    if (ok) toast.success(ok > 1 ? `${ok} arquivos no repositório.` : "Arquivo no repositório.");
    setBusy(false);
    load();
  };

  const remove = async (f) => {
    if (!window.confirm(`Remover "${f.title}" do repositório?`)) return;
    try {
      await clientApi.delete(`/product-files/file/${f.id}`);
      toast.success("Arquivo removido.");
    } catch {
      toast.error("Não consegui remover o arquivo.");
    }
    load();
  };

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-[96] bg-black/80 backdrop-blur-sm flex justify-end" onClick={onClose}
      data-testid="produto-repositorio">
      <motion.aside initial={{ x: 420 }} animate={{ x: 0 }} exit={{ x: 420 }} transition={{ type: "spring", damping: 26 }}
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md bg-[#121212] border-l border-white/10 h-full overflow-auto">
        <div className="sticky top-0 bg-[#121212] border-b border-white/10 px-5 py-4 flex items-start justify-between gap-3">
          <div>
            <div className="text-[10px] uppercase tracking-widest text-accent-orange font-semibold flex items-center gap-1.5">
              <Boxes className="w-3 h-3" /> Repositório de arquivos
            </div>
            <h3 className="font-display text-xl text-white leading-tight">{product.name}</h3>
            <p className="text-[11px] text-neutral-500 mt-0.5">Projeto, memorial descritivo, tabela, plantas, licenças.</p>
          </div>
          <button onClick={onClose} data-testid="repositorio-fechar" className="p-2 text-neutral-400 hover:text-white"><X className="w-5 h-5" /></button>
        </div>

        <div className="p-5 space-y-4">
          {product.drive_folder_url && (
            <a href={product.drive_folder_url} target="_blank" rel="noopener noreferrer" data-testid="repositorio-drive"
              className="flex items-center gap-2 text-xs text-neutral-300 border border-white/12 rounded-xl px-4 py-3 hover:border-accent-yellow hover:text-accent-yellow transition-colors">
              <ExternalLink className="w-3.5 h-3.5" /> Abrir a pasta externa deste produto
            </a>
          )}

          <label className="block">
            <span className="text-[10px] uppercase tracking-widest font-semibold text-neutral-500">Tipo do próximo arquivo</span>
            <select value={docType} onChange={(e) => setDocType(e.target.value)} data-testid="repositorio-tipo"
              className="mt-1 w-full bg-black/40 border border-white/12 rounded-lg px-3 py-2.5 text-sm">
              {types.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </label>

          <div
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => { e.preventDefault(); setDragging(false); upload(e.dataTransfer.files); }}
            onClick={() => inputRef.current?.click()}
            data-testid="repositorio-dropzone"
            className={`rounded-2xl border-2 border-dashed p-7 text-center cursor-pointer transition-all ${
              dragging ? "border-accent-orange bg-accent-orange/5" : "border-white/15 hover:border-accent-orange/60"
            }`}>
            <input ref={inputRef} type="file" multiple className="hidden"
              onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
            {busy ? <Loader2 className="w-7 h-7 mx-auto text-accent-orange animate-spin" /> : <UploadCloud className="w-7 h-7 mx-auto text-neutral-500" />}
            <div className="font-display text-base mt-2 text-white">Arraste os arquivos aqui</div>
            <div className="text-[11px] text-neutral-500">PDF, imagem, planilha ou apresentação — até 80MB cada</div>
          </div>

          <div className="space-y-1.5">
            {files?.map((f) => (
              <div key={f.id} data-testid={`repositorio-arquivo-${f.id}`}
                className="flex items-center gap-2.5 px-3 py-2.5 rounded-lg border border-white/8 hover:border-white/20 transition-colors group">
                <FileText className="w-4 h-4 text-neutral-500 group-hover:text-accent-orange shrink-0" />
                <button onClick={() => openInline(`/product-files/file/${f.id}/download`)} className="min-w-0 flex-1 text-left">
                  <div className="text-xs text-white truncate">{f.title}</div>
                  <div className="text-[10px] text-neutral-500">{f.doc_type} · {Math.round((f.size || 0) / 1024).toLocaleString("pt-BR")} KB</div>
                </button>
                <button onClick={() => remove(f)} data-testid={`repositorio-remover-${f.id}`}
                  className="p-1.5 text-neutral-500 hover:text-rose-400 shrink-0"><Trash2 className="w-3.5 h-3.5" /></button>
              </div>
            ))}
            {files && !files.length && (
              <div className="text-[11px] text-neutral-500 text-center border border-dashed border-white/10 rounded-xl py-6">
                <FolderOpen className="w-5 h-5 mx-auto mb-1.5 text-neutral-600" />
                Repositório vazio. Comece pelo projeto e pelo memorial descritivo.
              </div>
            )}
          </div>
        </div>
      </motion.aside>
    </motion.div>
  );
}
