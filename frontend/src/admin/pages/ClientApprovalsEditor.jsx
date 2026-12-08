import React, { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Stamp, UploadCloud, Loader2, Trash2, Clock3, Check, Ban } from "lucide-react";
import { api } from "../lib/api";

const STATUS = {
  pendente: { label: "Pendente", cls: "bg-amber-500/10 text-amber-600", icon: Clock3 },
  aprovado: { label: "Aprovado", cls: "bg-emerald-500/10 text-emerald-600", icon: Check },
  reprovado: { label: "Reprovado", cls: "bg-rose-500/10 text-rose-600", icon: Ban },
};

/** Aprovações — a Places sobe o material e o cliente aprova no portal. */
export default function ClientApprovalsEditor() {
  const [clients, setClients] = useState([]);
  const [clientId, setClientId] = useState("");
  const [categories, setCategories] = useState([]);
  const [products, setProducts] = useState([]);
  const [contracts, setContracts] = useState([]);
  const [campaigns, setCampaigns] = useState([]);
  const [items, setItems] = useState([]);
  const [form, setForm] = useState({ category: "peca", product_id: "", contract_id: "", campaign_id: "", notes: "", ref_date: "" });
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef(null);

  useEffect(() => {
    api.get("/admin/clients-auth").then(({ data }) => setClients((data || []).filter((c) => !c.parent_client_id))).catch(() => {});
    api.get("/admin/client-approvals/meta").then(({ data }) => setCategories(data.categories || [])).catch(() => {});
  }, []);

  const load = useCallback(() => {
    if (!clientId) { setItems([]); return; }
    api.get("/admin/client-approvals", { params: { client_id: clientId } }).then(({ data }) => setItems(data.items || []));
    api.get("/admin/client-products", { params: { client_id: clientId } }).then(({ data }) => setProducts(data || []));
    api.get("/admin/client-contracts", { params: { client_id: clientId } }).then(({ data }) => setContracts(data.contracts || []));
    api.get("/admin/client-campaigns", { params: { client_id: clientId } }).then(({ data }) => setCampaigns(data || []));
  }, [clientId]);

  useEffect(() => { load(); }, [load]);

  const upload = async (files) => {
    const list = Array.from(files || []);
    if (!list.length) return;
    if (!clientId) return toast.error("Escolha o cliente.");
    setBusy(true);
    for (const file of list) {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("client_id", clientId);
      fd.append("title", file.name.replace(/\.[^.]+$/, ""));
      Object.entries(form).forEach(([k, v]) => fd.append(k, v));
      try {
        await api.post("/admin/client-approvals", fd, { headers: { "Content-Type": "multipart/form-data" } });
      } catch (e) { toast.error(e?.response?.data?.detail || `Falha em ${file.name}`); }
    }
    toast.success(`${list.length} item(ns) enviados para aprovação.`);
    setBusy(false);
    load();
  };

  const remove = async (a) => {
    if (!window.confirm(`Remover "${a.title}" das aprovações?`)) return;
    await api.delete(`/admin/client-approvals/${a.id}`);
    load();
  };

  return (
    <div data-testid="admin-approvals">
      <div className="flex items-center gap-3 mb-2">
        <Stamp className="w-6 h-6 text-accent-orange" />
        <h1 className="font-display text-4xl">Aprovações</h1>
      </div>
      <p className="text-sm text-neutral-500 mb-6 max-w-3xl">
        Suba peça em JPG, orçamento, texto, roteiro ou plano de mídia. Qualquer usuário da conta aprova no portal —
        e o registro mostra quem decidiu e quando.
      </p>

      <div className="grid md:grid-cols-3 gap-3 mb-4">
        <F label="Cliente">
          <select value={clientId} onChange={(e) => setClientId(e.target.value)} data-testid="approval-client"
            className="w-full border border-black/15 px-3 py-2 rounded text-sm">
            <option value="">— selecione —</option>
            {clients.map((c) => <option key={c.id} value={c.id}>{c.company || c.name} — {c.email}</option>)}
          </select>
        </F>
        <F label="Tipo de material">
          <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} data-testid="approval-category"
            className="w-full border border-black/15 px-3 py-2 rounded text-sm">
            {categories.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
          </select>
        </F>
        <F label="Produto (opcional)">
          <select value={form.product_id} onChange={(e) => setForm({ ...form, product_id: e.target.value, contract_id: "", campaign_id: "" })} data-testid="approval-product"
            className="w-full border border-black/15 px-3 py-2 rounded text-sm">
            <option value="">—</option>
            {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </F>
        <F label="Contrato / ciclo (opcional)">
          <select value={form.contract_id} onChange={(e) => setForm({ ...form, contract_id: e.target.value, campaign_id: "" })} data-testid="approval-contract"
            className="w-full border border-black/15 px-3 py-2 rounded text-sm">
            <option value="">—</option>
            {contracts
              .filter((c) => !form.product_id || c.is_umbrella || c.is_institutional || (c.product_ids || []).includes(form.product_id))
              .map((c) => <option key={c.id} value={c.id}>{c.cycle} · {c.product_name}</option>)}
          </select>
        </F>
        <F label="Campanha / projeto / ação">
          <select value={form.campaign_id} onChange={(e) => setForm({ ...form, campaign_id: e.target.value })} data-testid="approval-campaign"
            className="w-full border border-black/15 px-3 py-2 rounded text-sm">
            <option value="">—</option>
            {campaigns
              .filter((c) => (!form.contract_id || c.contract_id === form.contract_id) && (!form.product_id || c.product_id === form.product_id))
              .map((c) => <option key={c.id} value={c.id}>{c.kind || "Campanha"}: {c.name}</option>)}
          </select>
        </F>
        <F label="Data de referência">
          <input type="date" value={form.ref_date} onChange={(e) => setForm({ ...form, ref_date: e.target.value })} data-testid="approval-date"
            className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
        </F>
        <div className="md:col-span-3">
          <F label="Observação para o cliente">
            <input value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} data-testid="approval-notes"
              placeholder="O que ele precisa olhar antes de aprovar" className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
          </F>
        </div>
      </div>

      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); upload(e.dataTransfer.files); }}
        onClick={() => inputRef.current?.click()}
        data-testid="approval-dropzone"
        className={`rounded-xl border-2 border-dashed p-8 text-center cursor-pointer transition-all ${
          dragging ? "border-accent-orange bg-accent-orange/5" : "border-black/15 hover:border-accent-orange/60"
        }`}>
        <input ref={inputRef} type="file" multiple className="hidden"
          onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
        {busy ? <Loader2 className="w-7 h-7 mx-auto text-accent-orange animate-spin" /> : <UploadCloud className="w-7 h-7 mx-auto text-neutral-400" />}
        <div className="font-display text-base mt-2">Arraste os arquivos para aprovação</div>
        <div className="text-xs text-neutral-500">JPG, PNG, PDF, MP4 — vários de uma vez, até 40MB cada</div>
      </div>

      <div className="mt-6 space-y-2" data-testid="approval-items">
        {items.map((a) => {
          const st = STATUS[a.status] || STATUS.pendente;
          return (
            <div key={a.id} className="border border-black/10 rounded-lg p-3 flex items-center gap-3" data-testid={`admin-approval-${a.id}`}>
              <span className={`text-[10px] uppercase tracking-widest px-2 py-1 rounded-full shrink-0 ${st.cls}`}>{st.label}</span>
              <div className="flex-1 min-w-0">
                <div className="text-sm font-semibold truncate">{a.title}</div>
                <div className="text-[10px] font-mono text-neutral-500">
                  {(categories.find((c) => c.id === a.category) || {}).label} ·{" "}
                  {campaigns.find((c) => c.id === a.campaign_id)?.name || a.campaign || "sem campanha"} · {a.ref_date}
                  {a.decided_by ? ` · decidido por ${a.decided_by}` : ""}
                </div>
                {a.decision_notes && <div className="text-xs text-neutral-600 mt-0.5">“{a.decision_notes}”</div>}
              </div>
              <button onClick={() => remove(a)} className="p-2 text-neutral-400 hover:text-rose-500"><Trash2 className="w-4 h-4" /></button>
            </div>
          );
        })}
        {clientId && !items.length && <div className="text-sm text-neutral-500 py-6 text-center border border-dashed border-black/10 rounded-lg">Nada enviado para aprovação ainda.</div>}
      </div>
    </div>
  );
}

function F({ label, children }) {
  return (<div><label className="text-xs text-neutral-500">{label}</label>{children}</div>);
}
