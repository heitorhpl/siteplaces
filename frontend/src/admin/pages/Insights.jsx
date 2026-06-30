import React, { useEffect, useState, useRef } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Editor } from "@tinymce/tinymce-react";
import { api } from "../lib/api";
import { toast } from "sonner";
import DropZone from "../components/DropZone";
import { Plus, Edit, Trash2, Save, ArrowLeft } from "lucide-react";

const EMPTY = { slug: "", title: "", topic: "", author: "", role: "", year: new Date().getFullYear(), readMin: 5, cover: "", excerpt: "", body: "", keyLearnings: [] };

function resolveSrc(u) { if (!u) return ""; if (u.startsWith("http")) return u; if (u.startsWith("/api/media/")) return `${process.env.REACT_APP_BACKEND_URL}${u}`; return u; }

export function InsightsList() {
  const [items, setItems] = useState([]);
  useEffect(() => { api.get("/content/insights").then(({ data }) => setItems(data)); }, []);
  const remove = async (id) => {
    if (!window.confirm("Excluir?")) return;
    await api.delete(`/admin/insights/${id}`);
    setItems(items.filter(i => i.id !== id));
    toast.success("Excluído.");
  };
  return (
    <div>
      <div className="flex justify-between items-end mb-6">
        <h1 className="font-display text-4xl">Insights</h1>
        <Link to="/admin/insights/new" className="bg-accent-yellow text-black text-sm font-semibold px-4 py-2 rounded-full" data-testid="insight-new"><Plus className="w-4 h-4 inline mr-1" /> Novo</Link>
      </div>
      <div className="space-y-2" data-testid="insights-list">
        {items.map((c) => (
          <div key={c.id} className="flex items-center gap-4 border border-black/10 p-3 rounded-md hover:bg-black/[0.02]">
            <div className="w-20 h-14 bg-neutral-200 overflow-hidden rounded">{c.cover && <img src={resolveSrc(c.cover)} alt="" className="w-full h-full object-cover" />}</div>
            <div className="flex-1 min-w-0"><div className="font-semibold truncate">{c.title}</div><div className="text-xs text-neutral-500">{c.author} · {c.topic} · {c.year}</div></div>
            <Link to={`/admin/insights/${c.id}`} className="text-xs border border-black/15 px-3 py-1.5 rounded"><Edit className="w-3 h-3 inline" /></Link>
            <button onClick={() => remove(c.id)} className="text-xs text-red-500 px-3 py-1.5"><Trash2 className="w-3 h-3 inline" /></button>
          </div>
        ))}
        {!items.length && <div className="text-sm text-neutral-500 text-center py-12">Nenhum insight ainda.</div>}
      </div>
    </div>
  );
}

export function InsightEditor() {
  const { id } = useParams();
  const navigate = useNavigate();
  const isNew = id === "new";
  const [item, setItem] = useState(EMPTY);
  const [loading, setLoading] = useState(!isNew);
  const [saving, setSaving] = useState(false);
  const editorRef = useRef(null);

  useEffect(() => {
    if (isNew) return;
    api.get(`/content/insights/${id}`).then(({ data }) => setItem({ ...EMPTY, ...data, keyLearnings: data.keyLearnings || [] })).finally(() => setLoading(false));
  }, [id, isNew]);

  const upd = (k, v) => setItem((s) => ({ ...s, [k]: v }));

  const save = async () => {
    setSaving(true);
    try {
      const body = editorRef.current ? editorRef.current.getContent() : item.body;
      const data = { ...item, body, year: Number(item.year), readMin: Number(item.readMin) };
      data.slug = data.slug || data.title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
      if (typeof data.keyLearnings === "string") data.keyLearnings = data.keyLearnings.split("\n").map(s => s.trim()).filter(Boolean);
      if (isNew) {
        const { data: created } = await api.post("/admin/insights", data);
        toast.success("Insight criado.");
        navigate(`/admin/insights/${created.id}`);
      } else {
        await api.put(`/admin/insights/${id}`, data);
        toast.success("Salvo.");
      }
    } catch { toast.error("Erro ao salvar."); }
    finally { setSaving(false); }
  };

  if (loading) return <div className="text-sm text-neutral-500">Carregando…</div>;

  return (
    <div>
      <div className="flex justify-between items-end mb-6">
        <div><Link to="/admin/insights" className="text-xs text-neutral-500 flex items-center gap-1"><ArrowLeft className="w-3 h-3" /> Voltar</Link><h1 className="font-display text-3xl mt-1">{isNew ? "Novo insight" : item.title}</h1></div>
        <div className="flex gap-2">
          {!isNew && item.slug && (<a href={`/insights/${item.slug}`} target="_blank" rel="noopener noreferrer" data-testid="insight-preview" className="text-sm border border-black/15 px-4 py-2.5 rounded-full hover:bg-black/5">Pré-visualizar ↗</a>)}
          <button onClick={save} disabled={saving} data-testid="insight-save" className="bg-black text-white text-sm px-5 py-2.5 rounded-full hover:bg-accent-orange disabled:opacity-50"><Save className="w-3 h-3 inline mr-1" /> Salvar</button>
        </div>
      </div>
      <div className="grid md:grid-cols-3 gap-6">
        <div className="md:col-span-2 space-y-3">
          <div><label className="text-xs text-neutral-500">Título</label><input value={item.title} onChange={(e) => upd("title", e.target.value)} data-testid="insight-title" className="w-full border border-black/15 px-3 py-2 rounded text-lg font-semibold" /></div>
          <div><label className="text-xs text-neutral-500">Slug</label><input value={item.slug} onChange={(e) => upd("slug", e.target.value)} className="w-full border border-black/15 px-3 py-2 rounded text-sm" /></div>
          <div><label className="text-xs text-neutral-500">Resumo</label><textarea value={item.excerpt} onChange={(e) => upd("excerpt", e.target.value)} rows={2} className="w-full border border-black/15 px-3 py-2 rounded text-sm" /></div>
          <div className="grid grid-cols-4 gap-2">
            <div><label className="text-xs text-neutral-500">Tópico</label><input value={item.topic} onChange={(e) => upd("topic", e.target.value)} className="w-full border border-black/15 px-2 py-2 rounded text-sm" /></div>
            <div><label className="text-xs text-neutral-500">Autor</label><input value={item.author} onChange={(e) => upd("author", e.target.value)} className="w-full border border-black/15 px-2 py-2 rounded text-sm" /></div>
            <div><label className="text-xs text-neutral-500">Cargo</label><input value={item.role} onChange={(e) => upd("role", e.target.value)} className="w-full border border-black/15 px-2 py-2 rounded text-sm" /></div>
            <div><label className="text-xs text-neutral-500">Min leitura</label><input type="number" value={item.readMin} onChange={(e) => upd("readMin", e.target.value)} className="w-full border border-black/15 px-2 py-2 rounded text-sm" /></div>
          </div>
          <div><label className="text-xs text-neutral-500 mb-2 block">Corpo do artigo</label>
            <Editor
              tinymceScriptSrc="https://cdn.jsdelivr.net/npm/tinymce@7/tinymce.min.js"
              onInit={(_e, editor) => (editorRef.current = editor)}
              initialValue={item.body || "<p></p>"}
              init={{
                height: 500, menubar: false,
                plugins: "lists link image autolink code preview quickbars wordcount",
                toolbar: "undo redo | h2 h3 | bold italic | bullist numlist | blockquote link image | removeformat code",
                content_style: "body{font-family:Poppins,sans-serif;font-size:15px;line-height:1.7;}",
                license_key: "gpl",
              }}
            />
          </div>
          <div><label className="text-xs text-neutral-500">Principais aprendizados (1 por linha)</label><textarea value={Array.isArray(item.keyLearnings) ? item.keyLearnings.join("\n") : item.keyLearnings} onChange={(e) => upd("keyLearnings", e.target.value)} rows={4} className="w-full border border-black/15 px-3 py-2 rounded text-sm font-mono" /></div>
        </div>
        <aside>
          <div className="text-xs uppercase tracking-widest text-neutral-500 mb-2">Capa</div>
          {item.cover && <img src={resolveSrc(item.cover)} alt="" className="w-full aspect-video object-cover rounded mb-2" />}
          <DropZone multiple={false} onUploaded={(f) => upd("cover", f.url)} />
          <input value={item.cover || ""} onChange={(e) => upd("cover", e.target.value)} placeholder="ou URL" className="w-full text-xs border border-black/15 px-2 py-1.5 rounded mt-2" />
          <div className="mt-4"><label className="text-xs text-neutral-500">Ano</label><input type="number" value={item.year} onChange={(e) => upd("year", e.target.value)} className="w-full border border-black/15 px-2 py-2 rounded text-sm" /></div>
        </aside>
      </div>
    </div>
  );
}
