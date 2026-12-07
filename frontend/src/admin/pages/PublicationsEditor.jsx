import React, { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { BookOpen, UploadCloud, Loader2, Trash2, FileText, Eye } from "lucide-react";
import { api } from "../lib/api";

const CATEGORIES = [
  { id: "tendencias", label: "Tendências" },
  { id: "mercado", label: "Panorama de mercado" },
  { id: "pesquisa", label: "Pesquisa" },
  { id: "cases", label: "Cases e benchmarks" },
  { id: "guia", label: "Guia prático" },
];

/** Publicações Exclusivas — a Places publica PDFs para todos os clientes ou
 *  para um cliente específico. O cliente recebe aviso no menu ao logar. */
export default function PublicationsEditor() {
  const [pubs, setPubs] = useState([]);
  const [clients, setClients] = useState([]);
  const [form, setForm] = useState({ title: "", summary: "", category: "mercado", audience: "all" });
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef(null);

  const load = () => {
    api.get("/admin/publications").then(({ data }) => setPubs(data || [])).catch(() => setPubs([]));
  };

  useEffect(() => {
    load();
    api.get("/admin/clients-auth").then(({ data }) => setClients((data || []).filter((c) => !c.is_deleted))).catch(() => {});
  }, []);

  const upload = async (files) => {
    const file = Array.from(files)[0];
    if (!file) return;
    if (!form.title.trim()) return toast.error("Dê um título à publicação antes de subir o PDF.");
    setBusy(true);
    const fd = new FormData();
    fd.append("file", file);
    fd.append("title", form.title);
    fd.append("summary", form.summary);
    fd.append("category", form.category);
    fd.append("audience", form.audience);
    try {
      await api.post("/admin/publications", fd, { headers: { "Content-Type": "multipart/form-data" } });
      toast.success("Publicação no ar. Os clientes já recebem o aviso.");
      setForm({ title: "", summary: "", category: form.category, audience: form.audience });
      load();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Falha ao publicar.");
    }
    setBusy(false);
  };

  const remove = async (p) => {
    if (!window.confirm(`Remover "${p.title}" da área do cliente?`)) return;
    await api.delete(`/admin/publications/${p.id}`);
    toast.success("Publicação removida.");
    load();
  };

  return (
    <div data-testid="admin-publications">
      <div className="flex items-center gap-3 mb-2">
        <BookOpen className="w-6 h-6 text-accent-orange" />
        <h1 className="font-display text-4xl">Publicações Exclusivas</h1>
      </div>
      <p className="text-sm text-neutral-500 mb-6 max-w-3xl">
        PDFs publicados para a área do cliente. Escolha se o material vai para todos os clientes ou só para um —
        quem recebe vê o aviso no menu e no login até abrir.
      </p>

      <div className="grid md:grid-cols-2 gap-4 mb-4">
        <div>
          <label className="text-xs text-neutral-500">Título</label>
          <input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })}
            data-testid="pub-title" placeholder="Panorama do mercado imobiliário — 4º trimestre"
            className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
        </div>
        <div>
          <label className="text-xs text-neutral-500">Categoria</label>
          <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}
            data-testid="pub-category" className="w-full border border-black/15 px-3 py-2 rounded text-sm">
            {CATEGORIES.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
          </select>
        </div>
        <div className="md:col-span-2">
          <label className="text-xs text-neutral-500">Resumo (aparece no card)</label>
          <textarea value={form.summary} onChange={(e) => setForm({ ...form, summary: e.target.value })} rows={2}
            data-testid="pub-summary" className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
        </div>
        <div>
          <label className="text-xs text-neutral-500">Quem recebe</label>
          <select value={form.audience} onChange={(e) => setForm({ ...form, audience: e.target.value })}
            data-testid="pub-audience" className="w-full border border-black/15 px-3 py-2 rounded text-sm">
            <option value="all">Todos os clientes</option>
            {clients.map((c) => <option key={c.id} value={c.id}>{c.company || c.name} — {c.email}</option>)}
          </select>
        </div>
      </div>

      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); upload(e.dataTransfer.files); }}
        onClick={() => inputRef.current?.click()}
        data-testid="pub-dropzone"
        className={`rounded-xl border-2 border-dashed p-8 text-center cursor-pointer transition-all ${dragging ? "border-accent-orange bg-accent-orange/5" : "border-black/15 hover:border-accent-orange/60"}`}>
        <input ref={inputRef} type="file" accept=".pdf" className="hidden"
          onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
        {busy ? <Loader2 className="w-7 h-7 mx-auto text-accent-orange animate-spin" /> : <UploadCloud className="w-7 h-7 mx-auto text-neutral-400" />}
        <div className="font-display text-base mt-2">Arraste o PDF da publicação</div>
        <div className="text-xs text-neutral-500">.pdf — até 60MB</div>
      </div>

      <div className="mt-6">
        <div className="text-xs uppercase tracking-widest font-semibold text-neutral-500 mb-2">
          Publicadas ({pubs.length})
        </div>
        <div className="space-y-2">
          {pubs.map((p) => (
            <div key={p.id} className="border border-black/10 rounded-lg p-3 flex items-center gap-3" data-testid={`admin-pub-${p.id}`}>
              <FileText className="w-4 h-4 text-accent-orange shrink-0" />
              <div className="flex-1 min-w-0">
                <div className="text-sm truncate font-semibold">{p.title}</div>
                <div className="text-[10px] font-mono text-neutral-500">
                  {p.category} · {p.audience === "all" ? "todos os clientes" : (clients.find((c) => c.id === p.audience)?.company || p.audience)} ·{" "}
                  {Math.round((p.size || 0) / 1024).toLocaleString("pt-BR")} KB · {new Date(p.created_at).toLocaleDateString("pt-BR")}
                </div>
              </div>
              <span className="text-[11px] text-neutral-500 flex items-center gap-1 shrink-0"><Eye className="w-3 h-3" /> {p.reads || 0}</span>
              <button onClick={() => remove(p)} data-testid={`admin-pub-remove-${p.id}`}
                className="p-2 text-neutral-400 hover:text-rose-500"><Trash2 className="w-4 h-4" /></button>
            </div>
          ))}
          {!pubs.length && <div className="text-sm text-neutral-500 py-6 text-center border border-dashed border-black/10 rounded-lg">Nenhuma publicação ainda.</div>}
        </div>
      </div>
    </div>
  );
}
