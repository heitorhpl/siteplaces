import React, { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Boxes, UploadCloud, Loader2, Trash2, FileText } from "lucide-react";
import { api } from "../lib/api";

/** Repositório de arquivos por produto: projeto, memorial, tabela, plantas. */
export default function ClientProductFilesEditor() {
  const [clients, setClients] = useState([]);
  const [clientId, setClientId] = useState("");
  const [products, setProducts] = useState([]);
  const [productId, setProductId] = useState("");
  const [files, setFiles] = useState([]);
  const [types, setTypes] = useState([]);
  const [docType, setDocType] = useState("Projeto arquitetônico");
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef(null);

  useEffect(() => {
    api.get("/admin/clients-auth").then(({ data }) => setClients((data || []).filter((c) => !c.parent_client_id))).catch(() => {});
  }, []);

  useEffect(() => {
    setProductId("");
    if (!clientId) return setProducts([]);
    api.get("/admin/client-products", { params: { client_id: clientId } }).then(({ data }) => setProducts(data || []));
  }, [clientId]);

  const load = useCallback(() => {
    if (!productId) return setFiles([]);
    api.get("/admin/client-product-files", { params: { product_id: productId } }).then(({ data }) => {
      setFiles(data.files || []);
      setTypes(data.types || []);
    });
  }, [productId]);

  useEffect(() => { load(); }, [load]);

  const upload = async (list) => {
    const chosen = Array.from(list || []);
    if (!chosen.length) return;
    if (!productId) return toast.error("Escolha o produto.");
    setBusy(true);
    for (const file of chosen) {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("product_id", productId);
      fd.append("doc_type", docType);
      fd.append("title", file.name.replace(/\.[^.]+$/, ""));
      try {
        await api.post("/admin/client-product-files", fd, { headers: { "Content-Type": "multipart/form-data" } });
      } catch (e) { toast.error(e?.response?.data?.detail || `Falha em ${file.name}`); }
    }
    toast.success(`${chosen.length} arquivo(s) no repositório do produto.`);
    setBusy(false);
    load();
  };

  const remove = async (f) => {
    if (!window.confirm(`Remover "${f.title}"?`)) return;
    await api.delete(`/admin/client-product-files/${f.id}`);
    load();
  };

  return (
    <div data-testid="admin-product-files">
      <div className="flex items-center gap-3 mb-2">
        <Boxes className="w-6 h-6 text-accent-orange" />
        <h1 className="font-display text-4xl">Repositório do Produto</h1>
      </div>
      <p className="text-sm text-neutral-500 mb-6 max-w-3xl">
        Projeto, memorial descritivo, tabela de preços, plantas, licenças. Fica preso ao produto imobiliário e aparece
        na ficha dele na área do cliente — que também pode subir arquivos.
      </p>

      <div className="grid md:grid-cols-3 gap-3 mb-4">
        <F label="Cliente">
          <select value={clientId} onChange={(e) => setClientId(e.target.value)} data-testid="pf-client"
            className="w-full border border-black/15 px-3 py-2 rounded text-sm">
            <option value="">— selecione —</option>
            {clients.map((c) => <option key={c.id} value={c.id}>{c.company || c.name} — {c.email}</option>)}
          </select>
        </F>
        <F label="Produto">
          <select value={productId} onChange={(e) => setProductId(e.target.value)} data-testid="pf-product"
            className="w-full border border-black/15 px-3 py-2 rounded text-sm">
            <option value="">— selecione —</option>
            {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </F>
        <F label="Tipo do próximo arquivo">
          <select value={docType} onChange={(e) => setDocType(e.target.value)} data-testid="pf-type"
            className="w-full border border-black/15 px-3 py-2 rounded text-sm">
            {(types.length ? types : ["Projeto arquitetônico", "Memorial descritivo", "Outro"]).map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
        </F>
      </div>

      {productId && (
        <>
          <div
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => { e.preventDefault(); setDragging(false); upload(e.dataTransfer.files); }}
            onClick={() => inputRef.current?.click()}
            data-testid="pf-dropzone"
            className={`rounded-xl border-2 border-dashed p-8 text-center cursor-pointer transition-all ${
              dragging ? "border-accent-orange bg-accent-orange/5" : "border-black/15 hover:border-accent-orange/60"
            }`}>
            <input ref={inputRef} type="file" multiple className="hidden"
              onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
            {busy ? <Loader2 className="w-7 h-7 mx-auto text-accent-orange animate-spin" /> : <UploadCloud className="w-7 h-7 mx-auto text-neutral-400" />}
            <div className="font-display text-base mt-2">Arraste os arquivos do produto</div>
            <div className="text-xs text-neutral-500">PDF, imagem, planilha, apresentação — até 80MB cada</div>
          </div>

          <div className="mt-6 space-y-2" data-testid="pf-items">
            {files.map((f) => (
              <div key={f.id} className="border border-black/10 rounded-lg p-3 flex items-center gap-3" data-testid={`admin-pf-${f.id}`}>
                <FileText className="w-4 h-4 text-accent-orange shrink-0" />
                <div className="flex-1 min-w-0">
                  <div className="text-sm font-semibold truncate">{f.title}</div>
                  <div className="text-[10px] font-mono text-neutral-500">
                    {f.doc_type} · {Math.round((f.size || 0) / 1024).toLocaleString("pt-BR")} KB · por {f.uploaded_by}
                  </div>
                </div>
                <button onClick={() => remove(f)} className="p-2 text-neutral-400 hover:text-rose-500"><Trash2 className="w-4 h-4" /></button>
              </div>
            ))}
            {!files.length && <div className="text-sm text-neutral-500 py-6 text-center border border-dashed border-black/10 rounded-lg">Repositório vazio.</div>}
          </div>
        </>
      )}
    </div>
  );
}

function F({ label, children }) {
  return (<div><label className="text-xs text-neutral-500">{label}</label>{children}</div>);
}
