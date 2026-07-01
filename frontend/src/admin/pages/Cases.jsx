import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, API_BASE } from "../lib/api";
import { toast } from "sonner";
import DropZone from "../components/DropZone";
import SortableImages from "../components/SortableImages";
import { Plus, Edit, Trash2, Save, ArrowLeft } from "lucide-react";

const EMPTY_CASE = {
  slug: "", title: "", concept: "", developer: "", director: "", type: "", year: new Date().getFullYear(),
  city: "", state: "", typologies: "", sizes: "", period: "", categories: [], services: [], featured: false,
  cover: "", gallery: [], video_url: "", situation: "", solution: "", strategy: "", deliveries: "", results: "",
  meta_title: "", meta_description: "", main_keyword: "", secondary_keywords: [], og_image: "", noindex: false,
};

function resolveSrc(u) {
  if (!u) return "";
  if (u.startsWith("http")) return u;
  if (u.startsWith("/api/media/")) return `${process.env.REACT_APP_BACKEND_URL}${u}`;
  return u;
}

export function CasesList() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = async () => { setLoading(true); const { data } = await api.get("/content/cases"); setItems(data); setLoading(false); };
  useEffect(() => { load(); }, []);

  const remove = async (id) => {
    if (!window.confirm("Excluir este case? Pode ser restaurado pelo histórico.")) return;
    await api.delete(`/admin/cases/${id}`);
    toast.success("Excluído.");
    load();
  };

  return (
    <div>
      <div className="flex justify-between items-end mb-6">
        <h1 className="font-display text-4xl">Cases</h1>
        <Link to="/admin/cases/new" className="bg-accent-yellow text-black text-sm font-semibold px-4 py-2 rounded-full" data-testid="case-new"><Plus className="w-4 h-4 inline mr-1" /> Novo case</Link>
      </div>
      {loading ? <div className="text-sm text-neutral-500">Carregando…</div> : (
        <div className="space-y-2" data-testid="cases-list">
          {items.map((c) => (
            <div key={c.id} className="flex items-center gap-4 border border-black/10 p-3 rounded-md hover:bg-black/[0.02]">
              <div className="w-24 h-16 bg-neutral-200 overflow-hidden rounded">{c.cover && <img src={resolveSrc(c.cover)} alt="" className="w-full h-full object-cover" />}</div>
              <div className="flex-1 min-w-0">
                <div className="font-semibold truncate">{c.title}</div>
                <div className="text-xs text-neutral-500 truncate">{c.developer} · {c.year} · {c.city}/{c.state} {c.featured && <span className="ml-2 text-accent-orange">★ destaque</span>}</div>
              </div>
              <Link to={`/admin/cases/${c.id}`} data-testid={`case-edit-${c.slug}`} className="text-xs border border-black/15 px-3 py-1.5 rounded hover:bg-black/5"><Edit className="w-3 h-3 inline" /> Editar</Link>
              <button onClick={() => remove(c.id)} className="text-xs text-red-500 px-3 py-1.5 hover:bg-red-50 rounded"><Trash2 className="w-3 h-3 inline" /></button>
            </div>
          ))}
          {!items.length && <div className="text-sm text-neutral-500 text-center py-12">Nenhum case ainda. Use &quot;Importar conteúdo inicial&quot; no dashboard.</div>}
        </div>
      )}
    </div>
  );
}

export function CaseEditor() {
  const { id } = useParams();
  const navigate = useNavigate();
  const isNew = id === "new";
  const [item, setItem] = useState(EMPTY_CASE);
  const [loading, setLoading] = useState(!isNew);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (isNew) return;
    api.get(`/content/cases/${id}`).then(({ data }) => setItem({ ...EMPTY_CASE, ...data })).finally(() => setLoading(false));
  }, [id, isNew]);

  const upd = (k, v) => setItem((s) => ({ ...s, [k]: v }));

  const save = async () => {
    setSaving(true);
    try {
      const data = { ...item };
      // Normalize arrays
      ["categories", "services", "secondary_keywords"].forEach(k => { if (typeof data[k] === "string") data[k] = data[k].split(",").map(s => s.trim()).filter(Boolean); });
      data.year = Number(data.year);
      data.slug = data.slug || data.title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
      if (isNew) {
        const { data: created } = await api.post("/admin/cases", data);
        toast.success("Case criado.");
        navigate(`/admin/cases/${created.id}`);
      } else {
        await api.put(`/admin/cases/${id}`, data);
        toast.success("Salvo. Versão anterior preservada.");
      }
    } catch (e) {
      toast.error("Erro ao salvar.");
    } finally { setSaving(false); }
  };

  if (loading) return <div className="text-sm text-neutral-500">Carregando…</div>;

  return (
    <div>
      <div className="flex justify-between items-end mb-6">
        <div>
          <Link to="/admin/cases" className="text-xs text-neutral-500 hover:text-black flex items-center gap-1"><ArrowLeft className="w-3 h-3" /> Voltar</Link>
          <h1 className="font-display text-3xl mt-1">{isNew ? "Novo case" : item.title || "Editar"}</h1>
        </div>
        <div className="flex gap-2">
          {!isNew && item.slug && (<a href={`/cases/${item.slug}`} target="_blank" rel="noopener noreferrer" data-testid="case-preview" className="text-sm border border-black/15 px-4 py-2.5 rounded-full hover:bg-black/5">Pré-visualizar ↗</a>)}
          <button onClick={save} disabled={saving} data-testid="case-save" className="bg-black text-white text-sm px-5 py-2.5 rounded-full hover:bg-accent-orange disabled:opacity-50"><Save className="w-3 h-3 inline mr-1" /> {saving ? "Salvando…" : "Salvar"}</button>
        </div>
      </div>

      <div className="grid md:grid-cols-3 gap-6">
        <div className="md:col-span-2 space-y-4">
          <Field label="Título" v={item.title} on={(v) => upd("title", v)} testid="case-title" />
          <Field label="Slug (URL)" v={item.slug} on={(v) => upd("slug", v)} placeholder="auto-gerado se vazio" testid="case-slug" />
          <Field label="Conceito/headline" v={item.concept} on={(v) => upd("concept", v)} />
          <div className="grid grid-cols-2 gap-3">
            <Field label="Incorporadora" v={item.developer} on={(v) => upd("developer", v)} />
            <Field label="Direção (nome de quem dirigiu)" v={item.director} on={(v) => upd("director", v)} testid="case-director" />
            <Field label="Tipo" v={item.type} on={(v) => upd("type", v)} />
            <Field label="Cidade" v={item.city} on={(v) => upd("city", v)} />
            <Field label="Estado (UF)" v={item.state} on={(v) => upd("state", v)} />
            <Field label="Ano" type="number" v={item.year} on={(v) => upd("year", v)} />
            <Field label="Período" v={item.period} on={(v) => upd("period", v)} />
            <Field label="Tipologias" v={item.typologies} on={(v) => upd("typologies", v)} />
            <Field label="Metragens" v={item.sizes} on={(v) => upd("sizes", v)} />
          </div>
          <Field label="Categorias (vírgulas)" v={Array.isArray(item.categories) ? item.categories.join(", ") : item.categories} on={(v) => upd("categories", v)} testid="case-categories" />
          <Field label="Serviços (vírgulas)" v={Array.isArray(item.services) ? item.services.join(", ") : item.services} on={(v) => upd("services", v)} />
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!!item.featured} onChange={(e) => upd("featured", e.target.checked)} data-testid="case-featured" /> Marcar como case em destaque na Home</label>
          <Area label="Situação" v={item.situation} on={(v) => upd("situation", v)} />
          <Area label="Solução" v={item.solution} on={(v) => upd("solution", v)} />
          <Area label="Estratégia" v={item.strategy} on={(v) => upd("strategy", v)} />
          <Area label="Entregas" v={item.deliveries} on={(v) => upd("deliveries", v)} />
          <Area label="Resultados" v={item.results} on={(v) => upd("results", v)} />

          {/* ============ SEO (Advanced) ============ */}
          <div className="border border-accent-orange/30 bg-orange-50/40 rounded-md p-4 mt-4" data-testid="case-seo-section">
            <div className="flex items-center gap-2 mb-3">
              <span className="text-[10px] uppercase tracking-widest bg-accent-orange text-white px-2 py-0.5 rounded">SEO Avançado</span>
              <span className="text-xs text-neutral-500">Sobrescreve os padrões globais em /admin/seo</span>
            </div>
            <div className="space-y-3">
              <div>
                <label className="text-xs text-neutral-500 flex justify-between"><span>Meta title (50-60 caracteres)</span><span className="font-mono">{(item.meta_title || "").length}/60</span></label>
                <input value={item.meta_title || ""} onChange={(e) => upd("meta_title", e.target.value)} data-testid="case-meta-title" placeholder="Ex: Reserva Jardins — 87% vendido em 90 dias | Case Places" className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
              </div>
              <div>
                <label className="text-xs text-neutral-500 flex justify-between"><span>Meta description (155-160 caracteres)</span><span className="font-mono">{(item.meta_description || "").length}/160</span></label>
                <textarea value={item.meta_description || ""} onChange={(e) => upd("meta_description", e.target.value)} rows={2} data-testid="case-meta-desc" placeholder="Resumo persuasivo — números + resultado." className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
              </div>
              <div className="grid md:grid-cols-2 gap-3">
                <div>
                  <label className="text-xs text-neutral-500">Palavra-chave principal</label>
                  <input value={item.main_keyword || ""} onChange={(e) => upd("main_keyword", e.target.value)} data-testid="case-main-kw" placeholder="ex: lançamento residencial goiânia" className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
                </div>
                <div>
                  <label className="text-xs text-neutral-500">Palavras-chave secundárias (vírgulas)</label>
                  <input value={Array.isArray(item.secondary_keywords) ? item.secondary_keywords.join(", ") : (item.secondary_keywords || "")} onChange={(e) => upd("secondary_keywords", e.target.value)} data-testid="case-secondary-kw" placeholder="alto padrão, VGV, apartamento" className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
                </div>
              </div>
              <div>
                <label className="text-xs text-neutral-500">Imagem OG específica (URL 1200×630 — usa a Capa se vazio)</label>
                <input value={item.og_image || ""} onChange={(e) => upd("og_image", e.target.value)} data-testid="case-og-image" placeholder="URL customizada opcional" className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
              </div>
              <label className="flex items-center gap-2 text-xs"><input type="checkbox" checked={!!item.noindex} onChange={(e) => upd("noindex", e.target.checked)} data-testid="case-noindex" /> Marcar este case como <code>noindex</code></label>
            </div>
          </div>
        </div>

        <aside className="space-y-6">
          <div>
            <div className="text-xs uppercase tracking-widest text-neutral-500 mb-2">Capa</div>
            {item.cover && <img src={resolveSrc(item.cover)} alt="" className="w-full aspect-video object-cover rounded mb-2" />}
            <DropZone multiple={false} onUploaded={(f) => upd("cover", f.url)} />
            <input value={item.cover || ""} onChange={(e) => upd("cover", e.target.value)} placeholder="ou cole uma URL" className="w-full text-xs border border-black/15 px-2 py-1.5 rounded mt-2" data-testid="case-cover-url" />
          </div>
          <div>
            <div className="text-xs uppercase tracking-widest text-neutral-500 mb-2 flex justify-between items-center"><span>Galeria · arraste para reordenar</span><span className="text-[10px] text-neutral-400">{(item.gallery || []).length} fotos</span></div>
            <SortableImages items={item.gallery || []} onChange={(arr) => upd("gallery", arr)} />
            <div className="mt-3"><DropZone multiple onUploaded={(arr) => upd("gallery", [...(item.gallery || []), ...arr.map((a) => a.url)])} /></div>
          </div>
          <div>
            <div className="text-xs uppercase tracking-widest text-neutral-500 mb-2">Vídeo do case</div>
            <p className="text-[10px] text-neutral-400 mb-2">Cole a URL do YouTube (ex: https://youtu.be/XXXX) OU faça upload de MP4/WebM abaixo. O vídeo aparece no topo da página, mesma proporção 16:9 da capa.</p>
            <input value={item.video_url || ""} onChange={(e) => upd("video_url", e.target.value)} placeholder="URL do YouTube, Vimeo ou vídeo direto" data-testid="case-video-url" className="w-full text-xs border border-black/15 px-2 py-1.5 rounded mb-2 font-mono" />
            <DropZone multiple={false} accept={{ "video/*": [".mp4", ".webm", ".mov", ".m4v"] }} hint="Vídeos · até 100MB" onUploaded={(f) => upd("video_url", f.url)} />
          </div>
        </aside>
      </div>
    </div>
  );
}

function Field({ label, v, on, type = "text", placeholder, testid }) {
  return (<div><label className="text-xs text-neutral-500">{label}</label><input type={type} value={v ?? ""} onChange={(e) => on(e.target.value)} placeholder={placeholder} data-testid={testid} className="w-full border border-black/15 px-3 py-2 rounded text-sm" /></div>);
}
function Area({ label, v, on }) {
  return (<div><label className="text-xs text-neutral-500">{label}</label><textarea value={v ?? ""} onChange={(e) => on(e.target.value)} rows={3} className="w-full border border-black/15 px-3 py-2 rounded text-sm" /></div>);
}
