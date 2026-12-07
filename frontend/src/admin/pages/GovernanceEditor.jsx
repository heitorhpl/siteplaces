import React, { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import {
  Landmark, UploadCloud, Loader2, Trash2, FileText, Youtube, GripVertical, Plus, Save,
} from "lucide-react";
import { api } from "../lib/api";

/** Governança — blocos (PDF ou vídeo) de cada seção, reordenáveis arrastando. */
export default function GovernanceEditor() {
  const [sections, setSections] = useState([]);
  const [section, setSection] = useState("apresentacoes");
  const [items, setItems] = useState([]);
  const [clients, setClients] = useState([]);
  const [form, setForm] = useState({ title: "", summary: "", tag: "", audience: "all" });
  const [videoUrl, setVideoUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const dragId = useRef(null);
  const inputRef = useRef(null);

  const load = useCallback(() => {
    api.get("/admin/governance", { params: { section } }).then(({ data }) => {
      setSections(data.sections || []);
      setItems(data.items || []);
    }).catch(() => setItems([]));
  }, [section]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    api.get("/admin/clients-auth").then(({ data }) => setClients((data || []).filter((c) => !c.parent_client_id))).catch(() => {});
  }, []);

  const uploadPdf = async (files) => {
    const file = Array.from(files || [])[0];
    if (!file) return;
    if (!form.title.trim()) return toast.error("Dê um título ao bloco antes de subir o PDF.");
    setBusy(true);
    const fd = new FormData();
    fd.append("file", file);
    fd.append("section", section);
    Object.entries(form).forEach(([k, v]) => fd.append(k, v));
    try {
      await api.post("/admin/governance/pdf", fd, { headers: { "Content-Type": "multipart/form-data" } });
      toast.success("Bloco publicado.");
      setForm({ title: "", summary: "", tag: "", audience: form.audience });
      load();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Falha ao publicar.");
    }
    setBusy(false);
  };

  const addVideo = async () => {
    if (!form.title.trim()) return toast.error("Dê um título ao vídeo.");
    if (!videoUrl.trim()) return toast.error("Cole o link do YouTube.");
    setBusy(true);
    try {
      await api.post("/admin/governance/video", { ...form, section, video_url: videoUrl });
      toast.success("Vídeo publicado.");
      setForm({ title: "", summary: "", tag: "", audience: form.audience });
      setVideoUrl("");
      load();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Falha ao publicar vídeo.");
    }
    setBusy(false);
  };

  const remove = async (item) => {
    if (!window.confirm(`Remover "${item.title}"?`)) return;
    await api.delete(`/admin/governance/${item.id}`);
    load();
  };

  const onDrop = async (targetId) => {
    const from = items.findIndex((i) => i.id === dragId.current);
    const to = items.findIndex((i) => i.id === targetId);
    if (from < 0 || to < 0 || from === to) return;
    const next = [...items];
    next.splice(to, 0, next.splice(from, 1)[0]);
    setItems(next);
    await api.post("/admin/governance/reorder", { ids: next.map((i) => i.id) });
    toast.success("Ordem salva.");
  };

  return (
    <div data-testid="admin-governance">
      <div className="flex items-center gap-3 mb-2">
        <Landmark className="w-6 h-6 text-accent-orange" />
        <h1 className="font-display text-4xl">Governança</h1>
      </div>
      <p className="text-sm text-neutral-500 mb-6 max-w-3xl">
        Apresentações, SLA, regras operacionais e cultura. Cada bloco é um PDF ou um vídeo do YouTube —
        a ordem na área do cliente é a ordem desta lista, e você muda arrastando.
      </p>

      <div className="flex flex-wrap gap-2 mb-6">
        {sections.map((s) => (
          <button key={s.id} onClick={() => setSection(s.id)} data-testid={`gov-section-${s.id}`}
            className={`text-xs font-bold px-4 py-2 rounded-full border transition-colors ${
              section === s.id ? "bg-black text-white border-black" : "border-black/15 hover:border-accent-orange"
            }`}>{s.label}</button>
        ))}
      </div>

      <section className="border border-black/10 rounded-md p-5 mb-6">
        <div className="font-display text-xl mb-4 flex items-center gap-2"><Plus className="w-4 h-4" /> Novo bloco</div>
        <div className="grid md:grid-cols-2 gap-3 mb-4">
          <F label="Título *"><input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })}
            data-testid="gov-title" className="w-full border border-black/15 px-3 py-2 rounded text-sm" /></F>
          <F label="Etiqueta (ex: 2026, v3, obrigatório)"><input value={form.tag} onChange={(e) => setForm({ ...form, tag: e.target.value })}
            data-testid="gov-tag" className="w-full border border-black/15 px-3 py-2 rounded text-sm" /></F>
          <div className="md:col-span-2">
            <F label="Resumo (aparece no bloco)"><textarea rows={2} value={form.summary} onChange={(e) => setForm({ ...form, summary: e.target.value })}
              data-testid="gov-summary" className="w-full border border-black/15 px-3 py-2 rounded text-sm" /></F>
          </div>
          <F label="Quem vê"><select value={form.audience} onChange={(e) => setForm({ ...form, audience: e.target.value })}
            data-testid="gov-audience" className="w-full border border-black/15 px-3 py-2 rounded text-sm">
            <option value="all">Todos os clientes</option>
            {clients.map((c) => <option key={c.id} value={c.id}>{c.company || c.name} — {c.email}</option>)}
          </select></F>
        </div>

        <div className="grid md:grid-cols-2 gap-4">
          <div
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => { e.preventDefault(); setDragging(false); uploadPdf(e.dataTransfer.files); }}
            onClick={() => inputRef.current?.click()}
            data-testid="gov-dropzone"
            className={`rounded-xl border-2 border-dashed p-6 text-center cursor-pointer transition-all ${
              dragging ? "border-accent-orange bg-accent-orange/5" : "border-black/15 hover:border-accent-orange/60"
            }`}>
            <input ref={inputRef} type="file" accept=".pdf" className="hidden"
              onChange={(e) => { uploadPdf(e.target.files); e.target.value = ""; }} />
            {busy ? <Loader2 className="w-6 h-6 mx-auto text-accent-orange animate-spin" /> : <UploadCloud className="w-6 h-6 mx-auto text-neutral-400" />}
            <div className="font-display text-base mt-2">Arraste o PDF</div>
            <div className="text-xs text-neutral-500">até 60MB</div>
          </div>

          <div className="rounded-xl border border-black/15 p-5">
            <div className="flex items-center gap-2 text-sm font-semibold mb-2"><Youtube className="w-4 h-4 text-red-600" /> Bloco de vídeo</div>
            <input value={videoUrl} onChange={(e) => setVideoUrl(e.target.value)} data-testid="gov-video-url"
              placeholder="https://youtube.com/watch?v=…"
              className="w-full border border-black/15 px-3 py-2 rounded text-sm mb-2" />
            <button onClick={addVideo} disabled={busy} data-testid="gov-video-add"
              className="bg-black text-white text-sm px-5 py-2.5 rounded-full hover:bg-accent-orange disabled:opacity-50">
              <Save className="w-3 h-3 inline mr-1" /> Publicar vídeo
            </button>
          </div>
        </div>
      </section>

      <div className="text-xs uppercase tracking-widest font-semibold text-neutral-500 mb-2">
        Blocos desta seção ({items.length}) — arraste para reordenar
      </div>
      <div className="space-y-2" data-testid="gov-items">
        {items.map((item) => (
          <div key={item.id} draggable
            onDragStart={() => { dragId.current = item.id; }}
            onDragOver={(e) => e.preventDefault()}
            onDrop={() => onDrop(item.id)}
            data-testid={`gov-item-${item.id}`}
            className="border border-black/10 rounded-lg p-3 flex items-center gap-3 bg-white cursor-grab active:cursor-grabbing hover:border-accent-orange/50">
            <GripVertical className="w-4 h-4 text-neutral-400 shrink-0" />
            {item.kind === "video" ? <Youtube className="w-4 h-4 text-red-600 shrink-0" /> : <FileText className="w-4 h-4 text-accent-orange shrink-0" />}
            <div className="flex-1 min-w-0">
              <div className="text-sm font-semibold truncate">{item.title}</div>
              <div className="text-[10px] font-mono text-neutral-500">
                #{item.order} · {item.kind === "video" ? "vídeo" : "pdf"}
                {item.tag ? ` · ${item.tag}` : ""} · {item.audience === "all" ? "todos os clientes" : (clients.find((c) => c.id === item.audience)?.company || item.audience)}
              </div>
            </div>
            <button onClick={() => remove(item)} data-testid={`gov-remove-${item.id}`}
              className="p-2 text-neutral-400 hover:text-rose-500"><Trash2 className="w-4 h-4" /></button>
          </div>
        ))}
        {!items.length && <div className="text-sm text-neutral-500 py-6 text-center border border-dashed border-black/10 rounded-lg">Nenhum bloco nesta seção.</div>}
      </div>
    </div>
  );
}

function F({ label, children }) {
  return (<div><label className="text-xs text-neutral-500">{label}</label>{children}</div>);
}
