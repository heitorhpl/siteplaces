import React, { useEffect, useState } from "react";
import { api } from "../lib/api";
import { toast } from "sonner";
import { Save, Plus, Trash2 } from "lucide-react";

/**
 * CareersConfigEditor — form-based editor for the `careers_config` KV.
 * Replaces the raw JSON KVEditor for a much friendlier UX. All fields land
 * back in the same KV document, so no backend changes are required and the
 * public Carreiras page (which reads via useLangKV) picks up the changes
 * immediately after saving.
 */
const DEFAULTS = {
  hero_title: "Venha ser Placer:",
  hero_highlight: "faça parte do nosso time.",
  hero_subtitle: "A gente constrói o futuro do marketing imobiliário no Brasil. E quer os melhores talentos por perto pra isso.",
  about_title: "Um time. Um propósito.",
  about_paragraphs: [
    "Somos uma agência de marketing imobiliário com quase 4 décadas de estrada. Trabalhamos com os maiores nomes do país e transformamos empreendimentos em cases inesquecíveis.",
    "Aqui, as pessoas vêm antes do resultado — e é por isso que os resultados vêm.",
  ],
  culture_title: "Independente da vaga, você é a pessoa ideal se…",
  culture_bullets: [],
};

export default function CareersConfigEditor() {
  const [cfg, setCfg] = useState(DEFAULTS);
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get("/content/kv/careers_config")
      .then(({ data }) => data && typeof data === "object" && setCfg({ ...DEFAULTS, ...data }))
      .finally(() => setLoading(false));
  }, []);

  const upd = (k, v) => setCfg((s) => ({ ...s, [k]: v }));
  const updList = (key, i, v) => setCfg((s) => { const a = [...(s[key] || [])]; a[i] = v; return { ...s, [key]: a }; });
  const addItem = (key) => setCfg((s) => ({ ...s, [key]: [...(s[key] || []), ""] }));
  const removeItem = (key, i) => setCfg((s) => ({ ...s, [key]: (s[key] || []).filter((_, j) => j !== i) }));

  const save = async () => {
    setSaving(true);
    try {
      const clean = {
        ...cfg,
        about_paragraphs: (cfg.about_paragraphs || []).map(s => (s || "").trim()).filter(Boolean),
        culture_bullets: (cfg.culture_bullets || []).map(s => (s || "").trim()).filter(Boolean),
      };
      await api.put("/content/kv/careers_config", { value: clean });
      setCfg(clean);
      toast.success("Config Carreiras salva.");
    } catch { toast.error("Erro ao salvar."); }
    finally { setSaving(false); }
  };

  if (loading) return <div className="text-sm text-neutral-500">Carregando…</div>;

  return (
    <div className="max-w-4xl">
      <div className="flex justify-between items-end mb-6">
        <div>
          <h1 className="font-display text-4xl">Config Carreiras</h1>
          <div className="text-xs text-neutral-500 mt-1">Título, subtítulo e blocos da página /carreiras.</div>
        </div>
        <button onClick={save} disabled={saving} data-testid="careers-cfg-save" className="text-xs px-4 py-2 bg-black text-white rounded-full disabled:opacity-40 hover:bg-accent-orange transition-colors">
          <Save className="w-3 h-3 inline mr-1" /> {saving ? "Salvando…" : "Salvar"}
        </button>
      </div>

      <section className="border border-black/10 rounded-md p-5 mb-5">
        <div className="font-semibold text-sm mb-4">Hero (topo da página)</div>
        <div className="space-y-3">
          <Field label="Título principal (parte preta)" hint='Ex: "Venha ser Placer:"'>
            <input value={cfg.hero_title || ""} onChange={(e) => upd("hero_title", e.target.value)} data-testid="careers-hero-title" className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
          </Field>
          <Field label="Destaque (parte laranja)" hint='Ex: "faça parte do nosso time."'>
            <input value={cfg.hero_highlight || ""} onChange={(e) => upd("hero_highlight", e.target.value)} data-testid="careers-hero-highlight" className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
          </Field>
          <Field label="Subtítulo" hint="Texto de apoio abaixo do título grande.">
            <textarea rows={3} value={cfg.hero_subtitle || ""} onChange={(e) => upd("hero_subtitle", e.target.value)} data-testid="careers-hero-subtitle" className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
          </Field>
        </div>
      </section>

      <section className="border border-black/10 rounded-md p-5 mb-5">
        <div className="font-semibold text-sm mb-4">Sobre nós</div>
        <Field label="Título da seção" hint='Ex: "Um time. Um propósito."'>
          <input value={cfg.about_title || ""} onChange={(e) => upd("about_title", e.target.value)} data-testid="careers-about-title" className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
        </Field>
        <div className="mt-3">
          <div className="text-xs text-neutral-500 mb-1">Parágrafos</div>
          <div className="space-y-2">
            {(cfg.about_paragraphs || []).map((p, i) => (
              <div key={i} className="flex items-start gap-2">
                <textarea rows={2} value={p} onChange={(e) => updList("about_paragraphs", i, e.target.value)} data-testid={`careers-about-p-${i}`} className="flex-1 border border-black/15 px-3 py-2 rounded text-sm" />
                <button onClick={() => removeItem("about_paragraphs", i)} className="text-red-500 hover:bg-red-50 p-2 rounded" data-testid={`careers-about-p-del-${i}`}><Trash2 className="w-4 h-4" /></button>
              </div>
            ))}
          </div>
          <button onClick={() => addItem("about_paragraphs")} className="mt-3 text-xs bg-accent-yellow px-3 py-1.5 rounded-full font-semibold hover:bg-black hover:text-white transition-colors" data-testid="careers-about-add"><Plus className="w-3 h-3 inline" /> Adicionar parágrafo</button>
        </div>
      </section>

      <section className="border border-black/10 rounded-md p-5">
        <div className="font-semibold text-sm mb-4">Cultura (você é a pessoa ideal se…)</div>
        <Field label="Título da seção">
          <input value={cfg.culture_title || ""} onChange={(e) => upd("culture_title", e.target.value)} data-testid="careers-culture-title" className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
        </Field>
        <div className="mt-3">
          <div className="text-xs text-neutral-500 mb-1">Bullets (cards numerados)</div>
          <div className="space-y-2">
            {(cfg.culture_bullets || []).map((b, i) => (
              <div key={i} className="flex items-start gap-2">
                <div className="w-6 h-6 mt-1 rounded-full bg-accent-orange/20 text-accent-orange flex items-center justify-center font-bold text-[10px]">{String(i + 1).padStart(2, "0")}</div>
                <textarea rows={2} value={b} onChange={(e) => updList("culture_bullets", i, e.target.value)} data-testid={`careers-culture-b-${i}`} className="flex-1 border border-black/15 px-3 py-2 rounded text-sm" />
                <button onClick={() => removeItem("culture_bullets", i)} className="text-red-500 hover:bg-red-50 p-2 rounded" data-testid={`careers-culture-b-del-${i}`}><Trash2 className="w-4 h-4" /></button>
              </div>
            ))}
          </div>
          <button onClick={() => addItem("culture_bullets")} className="mt-3 text-xs bg-accent-yellow px-3 py-1.5 rounded-full font-semibold hover:bg-black hover:text-white transition-colors" data-testid="careers-culture-add"><Plus className="w-3 h-3 inline" /> Adicionar bullet</button>
        </div>
      </section>
    </div>
  );
}

function Field({ label, hint, children }) {
  return (
    <div>
      <label className="text-xs font-semibold text-neutral-700 block mb-1">{label}</label>
      {children}
      {hint && <div className="text-[11px] text-neutral-500 mt-1">{hint}</div>}
    </div>
  );
}
