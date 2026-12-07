import React, { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import {
  FileSignature, Plus, Trash2, UploadCloud, Loader2, FileText, Barcode, ReceiptText, Save,
} from "lucide-react";
import { api } from "../lib/api";

const EMPTY = { product_ids: [], cycle_number: 1, renewal_of: "", is_institutional: false,
  number: "", scope: "", start_date: "", end_date: "", monthly_value: "", status: "Ativo" };

/** Contratos do cliente + boletos e notas fiscais (PDF por arrastar). */
export default function ClientContractsEditor() {
  const [clients, setClients] = useState([]);
  const [clientId, setClientId] = useState("");
  const [products, setProducts] = useState([]);
  const [meta, setMeta] = useState({ cycles: [], status: [], billing_status: [] });
  const [contracts, setContracts] = useState([]);
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/admin/clients-auth").then(({ data }) => setClients((data || []).filter((c) => !c.parent_client_id))).catch(() => {});
    api.get("/admin/client-contracts/meta").then(({ data }) => setMeta(data)).catch(() => {});
  }, []);

  const load = useCallback(() => {
    if (!clientId) return setContracts([]);
    api.get("/admin/client-contracts", { params: { client_id: clientId } }).then(({ data }) => setContracts(data.contracts || []));
    api.get("/admin/client-products", { params: { client_id: clientId } }).then(({ data }) => setProducts(data || []));
  }, [clientId]);

  useEffect(() => { load(); }, [load]);

  const create = async () => {
    if (!clientId) return toast.error("Escolha o cliente.");
    setBusy(true);
    try {
      await api.post("/admin/client-contracts", { ...form, client_id: clientId });
      toast.success("Contrato criado.");
      setForm(EMPTY);
      load();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Falha ao criar contrato.");
    }
    setBusy(false);
  };

  const patch = async (id, payload) => {
    await api.patch(`/admin/client-contracts/${id}`, payload);
    load();
  };

  const removeContract = async (c) => {
    if (!window.confirm(`Remover o contrato de ${c.product_name}? Boletos e notas saem junto.`)) return;
    await api.delete(`/admin/client-contracts/${c.id}`);
    toast.success("Contrato removido.");
    load();
  };

  return (
    <div data-testid="admin-contracts">
      <div className="flex items-center gap-3 mb-2">
        <FileSignature className="w-6 h-6 text-accent-orange" />
        <h1 className="font-display text-4xl">Contratos & Faturamento</h1>
      </div>
      <p className="text-sm text-neutral-500 mb-6 max-w-3xl">
        O contrato define o ciclo e alimenta a barra de vida na Visão Geral do cliente. Dentro dele ficam os boletos
        até o fim do ciclo e as notas fiscais emitidas — arraste os PDFs para a coluna certa.
      </p>

      <div className="mb-5 max-w-md">
        <label className="text-xs text-neutral-500">Cliente</label>
        <select value={clientId} onChange={(e) => setClientId(e.target.value)} data-testid="contract-client"
          className="w-full border border-black/15 px-3 py-2 rounded text-sm">
          <option value="">— selecione —</option>
          {clients.map((c) => <option key={c.id} value={c.id}>{c.company || c.name} — {c.email}</option>)}
        </select>
      </div>

      {clientId && (
        <>
          <section className="border border-black/10 rounded-md p-5 mb-6">
            <div className="font-display text-xl mb-4 flex items-center gap-2"><Plus className="w-4 h-4" /> Novo contrato</div>
            <div className="grid md:grid-cols-3 gap-3">
              <div className={`md:col-span-3 ${form.is_institutional ? "opacity-40 pointer-events-none" : ""}`}>
                <label className="text-xs text-neutral-500">
                  Produtos cobertos por este contrato <span className="text-neutral-400">(nenhum marcado = guarda-chuva, cobre a carteira toda)</span>
                </label>
                <div className="flex flex-wrap gap-2 mt-1" data-testid="contract-products">
                  {products.map((p) => {
                    const on = form.product_ids.includes(p.id);
                    return (
                      <button key={p.id} type="button" data-testid={`contract-product-${p.id}`}
                        onClick={() => setForm({ ...form, product_ids: on ? form.product_ids.filter((x) => x !== p.id) : [...form.product_ids, p.id] })}
                        className={`text-xs px-3 py-1.5 rounded-full border transition-colors ${
                          on ? "bg-black text-white border-black" : "border-black/15 hover:border-accent-orange"
                        }`}>{p.name}</button>
                    );
                  })}
                  {!products.length && <span className="text-xs text-neutral-500">Este cliente ainda não tem produtos cadastrados.</span>}
                </div>
              </div>
              <F label="Ciclo do contrato">
                <select value={form.cycle_number} onChange={(e) => setForm({ ...form, cycle_number: Number(e.target.value) })}
                  data-testid="contract-cycle" className="w-full border border-black/15 px-3 py-2 rounded text-sm">
                  {(meta.cycles || []).map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
                </select>
              </F>
              <F label="Renovação de (contrato anterior)">
                <select value={form.renewal_of} onChange={(e) => setForm({ ...form, renewal_of: e.target.value })}
                  data-testid="contract-renewal-of" className="w-full border border-black/15 px-3 py-2 rounded text-sm">
                  <option value="">— é o primeiro do ciclo —</option>
                  {contracts.map((c) => <option key={c.id} value={c.id}>{c.cycle} · {c.product_name}{c.number ? ` · ${c.number}` : ""}</option>)}
                </select>
              </F>
              <F label="Natureza">
                <select value={form.is_institutional ? "1" : "0"} onChange={(e) => setForm({ ...form, is_institutional: e.target.value === "1", product_ids: e.target.value === "1" ? [] : form.product_ids })}
                  data-testid="contract-institutional" className="w-full border border-black/15 px-3 py-2 rounded text-sm">
                  <option value="0">De produto (ou guarda-chuva da carteira)</option>
                  <option value="1">Institucional — da incorporadora</option>
                </select>
              </F>
              <F label="Número / identificação"><input value={form.number} onChange={(e) => setForm({ ...form, number: e.target.value })}
                data-testid="contract-number" className="w-full border border-black/15 px-3 py-2 rounded text-sm" /></F>
              <F label="Início *"><input type="date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })}
                data-testid="contract-start" className="w-full border border-black/15 px-3 py-2 rounded text-sm" /></F>
              <F label="Término *"><input type="date" value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })}
                data-testid="contract-end" className="w-full border border-black/15 px-3 py-2 rounded text-sm" /></F>
              <F label="Valor mensal (texto livre)"><input value={form.monthly_value} onChange={(e) => setForm({ ...form, monthly_value: e.target.value })}
                placeholder="R$ 18.500,00" data-testid="contract-value" className="w-full border border-black/15 px-3 py-2 rounded text-sm" /></F>
              <F label="Status">
                <select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}
                  data-testid="contract-status" className="w-full border border-black/15 px-3 py-2 rounded text-sm">
                  {meta.status.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </F>
              <div className="md:col-span-2">
                <F label="Escopo contratado"><input value={form.scope} onChange={(e) => setForm({ ...form, scope: e.target.value })}
                  placeholder="Branding + mídia + conteúdo" className="w-full border border-black/15 px-3 py-2 rounded text-sm" /></F>
              </div>
            </div>
            <button onClick={create} disabled={busy} data-testid="contract-save"
              className="mt-4 bg-black text-white text-sm px-5 py-2.5 rounded-full hover:bg-accent-orange disabled:opacity-50">
              <Save className="w-3 h-3 inline mr-1" /> Criar contrato
            </button>
          </section>

          <div className="space-y-4">
            {contracts.map((c) => (
              <ContractCard key={c.id} contract={c} meta={meta} onReload={load} onRemove={removeContract} onPatch={patch} />
            ))}
            {!contracts.length && <div className="text-sm text-neutral-500 py-8 text-center border border-dashed border-black/10 rounded-lg">Nenhum contrato para este cliente.</div>}
          </div>
        </>
      )}
    </div>
  );
}

function ContractCard({ contract: c, meta, onReload, onRemove, onPatch }) {
  const [busy, setBusy] = useState("");
  const pdfRef = useRef(null);

  const uploadContract = async (files) => {
    const file = Array.from(files || [])[0];
    if (!file) return;
    setBusy("pdf");
    const fd = new FormData();
    fd.append("file", file);
    try {
      await api.post(`/admin/client-contracts/${c.id}/pdf`, fd, { headers: { "Content-Type": "multipart/form-data" } });
      toast.success("Contrato assinado anexado.");
      onReload();
    } catch (e) { toast.error(e?.response?.data?.detail || "Falha no upload."); }
    setBusy("");
  };

  return (
    <section className="border border-black/10 rounded-md p-5" data-testid={`admin-contrato-${c.id}`}>
      <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
        <div>
          <div className="font-display text-xl">{c.product_name} <span className="text-sm text-neutral-500">· {c.cycle}</span></div>
          <div className="flex flex-wrap gap-1.5 my-1">
            {c.is_institutional ? (
              <span className="text-[10px] uppercase tracking-widest px-2 py-0.5 rounded-full bg-accent-orange text-black">institucional · incorporadora</span>
            ) : c.is_umbrella ? (
              <span className="text-[10px] uppercase tracking-widest px-2 py-0.5 rounded-full bg-black text-white">guarda-chuva · carteira toda</span>
            ) : c.products.map((p) => (
              <span key={p.id} className="text-[10px] px-2 py-0.5 rounded-full border border-black/15">{p.name}</span>
            ))}
          </div>
          <div className="text-xs text-neutral-500 font-mono">
            {c.number || "sem número"} · {c.start_date || "?"} → {c.end_date || "?"} · {c.status}
            {c.life?.pct != null && ` · ${c.life.pct}% do ciclo`}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <select value={c.status} onChange={(e) => onPatch(c.id, { status: e.target.value })}
            data-testid={`contrato-status-${c.id}`} className="border border-black/15 px-2 py-1.5 rounded text-xs">
            {meta.status.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <button onClick={() => pdfRef.current?.click()} data-testid={`contrato-upload-pdf-${c.id}`}
            className="text-xs border border-black/15 px-3 py-1.5 rounded-full hover:border-accent-orange flex items-center gap-1">
            {busy === "pdf" ? <Loader2 className="w-3 h-3 animate-spin" /> : <FileText className="w-3 h-3" />}
            {c.filename ? "Trocar PDF do contrato" : "Anexar PDF do contrato"}
          </button>
          <input ref={pdfRef} type="file" accept=".pdf" className="hidden"
            onChange={(e) => { uploadContract(e.target.files); e.target.value = ""; }} />
          <button onClick={() => onRemove(c)} data-testid={`contrato-remover-${c.id}`}
            className="p-2 text-neutral-400 hover:text-rose-500"><Trash2 className="w-4 h-4" /></button>
        </div>
      </div>

      <div className="grid md:grid-cols-2 gap-5">
        <BillingColumn contract={c} kind="boleto" title="Boletos do ciclo" icon={Barcode} meta={meta} onReload={onReload} />
        <BillingColumn contract={c} kind="nf" title="Notas fiscais" icon={ReceiptText} meta={meta} onReload={onReload} />
      </div>
    </section>
  );
}

function BillingColumn({ contract, kind, title, icon: Icon, meta, onReload }) {
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [competence, setCompetence] = useState("");
  const [due, setDue] = useState("");
  const [amount, setAmount] = useState("");
  const [status, setStatus] = useState("Em aberto");
  const inputRef = useRef(null);
  const items = kind === "boleto" ? contract.boletos : contract.notas;

  const upload = async (files) => {
    const list = Array.from(files || []);
    if (!list.length) return;
    setBusy(true);
    for (const file of list) {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("contract_id", contract.id);
      fd.append("kind", kind);
      fd.append("competence", competence || file.name.replace(/\.pdf$/i, ""));
      fd.append("due_date", due);
      fd.append("amount", amount);
      fd.append("status", status);
      try {
        await api.post("/admin/client-billing", fd, { headers: { "Content-Type": "multipart/form-data" } });
      } catch (e) { toast.error(e?.response?.data?.detail || `Falha em ${file.name}`); }
    }
    toast.success(`${list.length} arquivo(s) anexado(s).`);
    setBusy(false);
    onReload();
  };

  const remove = async (d) => {
    await api.delete(`/admin/client-billing/${d.id}`);
    onReload();
  };

  return (
    <div data-testid={`admin-${kind}-${contract.id}`}>
      <div className="flex items-center gap-2 mb-2">
        <Icon className="w-4 h-4 text-accent-orange" />
        <span className="text-xs uppercase tracking-widest font-semibold text-neutral-600">{title}</span>
        <span className="text-[10px] font-mono text-neutral-400">{items.length}</span>
      </div>

      <div className="grid grid-cols-2 gap-2 mb-2">
        <input value={competence} onChange={(e) => setCompetence(e.target.value)} placeholder="Competência (ex: 03/2027)"
          data-testid={`${kind}-competence-${contract.id}`} className="border border-black/15 px-2 py-1.5 rounded text-xs" />
        <input type="date" value={due} onChange={(e) => setDue(e.target.value)}
          data-testid={`${kind}-due-${contract.id}`} className="border border-black/15 px-2 py-1.5 rounded text-xs" />
        <input value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="Valor"
          data-testid={`${kind}-amount-${contract.id}`} className="border border-black/15 px-2 py-1.5 rounded text-xs" />
        <select value={status} onChange={(e) => setStatus(e.target.value)}
          data-testid={`${kind}-status-${contract.id}`} className="border border-black/15 px-2 py-1.5 rounded text-xs">
          {meta.billing_status.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>

      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); upload(e.dataTransfer.files); }}
        onClick={() => inputRef.current?.click()}
        data-testid={`${kind}-dropzone-${contract.id}`}
        className={`rounded-lg border-2 border-dashed p-4 text-center cursor-pointer text-xs transition-all ${
          dragging ? "border-accent-orange bg-accent-orange/5" : "border-black/15 hover:border-accent-orange/60"
        }`}>
        <input ref={inputRef} type="file" accept=".pdf" multiple className="hidden"
          onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
        {busy ? <Loader2 className="w-5 h-5 mx-auto text-accent-orange animate-spin" /> : <UploadCloud className="w-5 h-5 mx-auto text-neutral-400" />}
        <div className="mt-1">Arraste PDFs — vários de uma vez</div>
      </div>

      <div className="mt-2 space-y-1">
        {items.map((d) => (
          <div key={d.id} className="flex items-center gap-2 border border-black/10 rounded px-2.5 py-1.5 text-xs" data-testid={`admin-doc-${d.id}`}>
            <FileText className="w-3 h-3 text-neutral-400 shrink-0" />
            <span className="flex-1 truncate">{d.competence || d.filename}</span>
            <span className="text-[10px] text-neutral-500">{d.status}</span>
            <button onClick={() => remove(d)} className="text-neutral-400 hover:text-rose-500"><Trash2 className="w-3 h-3" /></button>
          </div>
        ))}
      </div>
    </div>
  );
}

function F({ label, children }) {
  return (<div><label className="text-xs text-neutral-500">{label}</label>{children}</div>);
}
