import React, { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { BrainCircuit, UploadCloud, Loader2, FileSpreadsheet, Trash2 } from "lucide-react";
import { api } from "../lib/api";

/**
 * IntelUpload — a equipe Places sobe planilhas de inteligência em nome do
 * cliente. O arquivo entra no mesmo pool que o cliente vê em
 * /cliente/inteligencia, marcado como "enviado pela Places".
 */
const MODULES = [
  { id: "audiencia", label: "Audiência geral" },
  { id: "contatos", label: "Contatos gerais" },
  { id: "leads", label: "Leads no CRM" },
  { id: "visitas", label: "Visitas agendadas" },
  { id: "compradores", label: "Compradores" },
  { id: "sustentacao", label: "Sustentação" },
  { id: "pesquisas", label: "Pesquisas externas" },
];

export default function IntelUpload() {
  const [clients, setClients] = useState([]);
  const [clientId, setClientId] = useState("");
  const [products, setProducts] = useState([]);
  const [productId, setProductId] = useState("");
  const [module, setModule] = useState("compradores");
  const [sources, setSources] = useState([]);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef(null);

  useEffect(() => {
    api.get("/admin/clients-auth").then(({ data }) => {
      const list = (data || []).filter((c) => !c.is_deleted);
      setClients(list);
      if (list.length && !clientId) setClientId(list[0].id);
    }).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadSources = (cid) => {
    if (!cid) return;
    api.get(`/admin/intel/${cid}/sources`).then(({ data }) => setSources(data || [])).catch(() => setSources([]));
    api.get(`/admin/intel/${cid}/products`).then(({ data }) => {
      setProducts(data || []);
      setProductId((data || [])[0]?.id || "");
    }).catch(() => { setProducts([]); setProductId(""); });
  };

  useEffect(() => { loadSources(clientId); }, [clientId]);

  const upload = async (files) => {
    if (!clientId) return toast.error("Escolha o cliente primeiro.");
    if (!productId) return toast.error("Este cliente ainda não tem produto cadastrado — ele precisa criar um na área dele.");
    setBusy(true);
    for (const f of Array.from(files)) {
      const fd = new FormData();
      fd.append("file", f);
      fd.append("product_id", productId);
      try {
        const { data } = await api.post(`/admin/intel/${clientId}/${module}/upload`, fd, { headers: { "Content-Type": "multipart/form-data" } });
        toast.success(data.kind === "pdf"
          ? `${f.name} · documento anexado em ${module}`
          : `${f.name} · ${data.rows} linhas enviadas para ${module}`);
      } catch (e) {
        toast.error(e?.response?.data?.detail || `Falha ao enviar ${f.name}`);
      }
    }
    setBusy(false);
    loadSources(clientId);
  };

  return (
    <div data-testid="admin-intel-upload">
      <div className="flex items-center gap-3 mb-2">
        <BrainCircuit className="w-6 h-6 text-accent-orange" />
        <h1 className="font-display text-4xl">Inteligência — enviar planilhas</h1>
      </div>
      <p className="text-sm text-neutral-500 mb-6 max-w-3xl">
        Sobe planilhas de inteligência em nome do cliente. O arquivo aparece no pool de fontes dele em
        <code className="mx-1">/cliente/inteligencia</code> marcado como “enviado pela Places”, já alimentando o dashboard e os insights.
      </p>

      <div className="grid md:grid-cols-3 gap-4 mb-5">
        <div>
          <label className="text-xs text-neutral-500">Cliente</label>
          <select value={clientId} onChange={(e) => setClientId(e.target.value)} data-testid="intel-client-select"
            className="w-full border border-black/15 px-3 py-2 rounded text-sm">
            {clients.map((c) => <option key={c.id} value={c.id}>{c.company || c.name} — {c.email}</option>)}
          </select>
        </div>
        <div>
          <label className="text-xs text-neutral-500">Produto</label>
          <select value={productId} onChange={(e) => setProductId(e.target.value)} data-testid="intel-product-select"
            className="w-full border border-black/15 px-3 py-2 rounded text-sm">
            {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            {!products.length && <option value="">Cliente sem produto cadastrado</option>}
          </select>
        </div>
        <div>
          <label className="text-xs text-neutral-500">Módulo (etapa do funil)</label>
          <select value={module} onChange={(e) => setModule(e.target.value)} data-testid="intel-module-select"
            className="w-full border border-black/15 px-3 py-2 rounded text-sm">
            {MODULES.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
          </select>
        </div>
      </div>

      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); upload(e.dataTransfer.files); }}
        onClick={() => inputRef.current?.click()}
        data-testid="intel-admin-dropzone"
        className={`rounded-xl border-2 border-dashed p-8 text-center cursor-pointer transition-all ${dragging ? "border-accent-orange bg-accent-orange/5" : "border-black/15 hover:border-accent-orange/60"}`}>
        <input ref={inputRef} type="file" multiple accept=".xlsx,.xls,.csv,.pdf" className="hidden"
          onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
        {busy ? <Loader2 className="w-7 h-7 mx-auto text-accent-orange animate-spin" /> : <UploadCloud className="w-7 h-7 mx-auto text-neutral-400" />}
        <div className="font-display text-base mt-2">Arraste a planilha ou o PDF aqui</div>
        <div className="text-xs text-neutral-500">.xlsx · .xls · .csv · .pdf — até 25MB</div>
      </div>

      <div className="mt-6">
        <div className="text-xs uppercase tracking-widest font-semibold text-neutral-500 mb-2">
          Fontes já no pool deste cliente ({sources.length})
        </div>
        <div className="space-y-2">
          {sources.map((s) => (
            <div key={s.id} className="border border-black/10 rounded-lg p-3 flex items-center gap-3" data-testid={`admin-intel-source-${s.id}`}>
              <FileSpreadsheet className="w-4 h-4 text-accent-orange shrink-0" />
              <div className="flex-1 min-w-0">
                <div className="text-sm truncate">{s.filename}</div>
                <div className="text-[10px] font-mono text-neutral-500">
                  {s.module} · {(s.rows || 0).toLocaleString("pt-BR")} linhas · {(s.columns || []).length} colunas · {s.active ? "ativo" : "inativo"} · {s.uploaded_by}
                </div>
              </div>
            </div>
          ))}
          {!sources.length && <div className="text-sm text-neutral-500 py-6 text-center border border-dashed border-black/10 rounded-lg">Nenhuma planilha enviada para este cliente ainda.</div>}
        </div>
      </div>
    </div>
  );
}
