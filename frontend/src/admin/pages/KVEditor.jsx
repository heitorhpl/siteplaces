import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api } from "../lib/api";
import { toast } from "sonner";
import { Save, RotateCcw } from "lucide-react";

const TITLES = {
  site: "Configurações gerais", i18n: "Traduções PT/EN/ES", stats: "Números / Stats",
  timeline: "Linha do tempo", pillars: "4 Pilares", reasons: "15 Motivos",
  marquee: "Marquee de serviços", case_categories: "Categorias de cases", insight_topics: "Tópicos de insights",
  departments: "Departamentos", service_options: "Opções de contratação", client_categories: "Categorias de clientes",
  home_sections: "Textos / blocos da Home",
};

export default function KVEditor() {
  const { key } = useParams();
  const [value, setValue] = useState("");
  const [original, setOriginal] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    setLoading(true);
    api.get(`/content/kv/${key}`).then(({ data }) => {
      const json = JSON.stringify(data, null, 2);
      setValue(json); setOriginal(json);
    }).catch(() => { setValue("null"); setOriginal("null"); }).finally(() => setLoading(false));
  }, [key]);

  const save = async () => {
    try {
      const parsed = JSON.parse(value);
      setErr("");
      setSaving(true);
      await api.put(`/content/kv/${key}`, { value: parsed });
      setOriginal(value);
      toast.success("Salvo. A versão anterior foi guardada no histórico.");
    } catch (e) {
      if (e instanceof SyntaxError) { setErr("JSON inválido: " + e.message); return; }
      toast.error("Erro ao salvar.");
    } finally { setSaving(false); }
  };

  const reset = () => { setValue(original); setErr(""); };
  const isDirty = value !== original;

  return (
    <div>
      <div className="flex justify-between items-end mb-6">
        <div><h1 className="font-display text-3xl">{TITLES[key] || key}</h1><div className="text-xs text-neutral-500 mt-1">Edite em JSON. Cada alteração gera uma nova versão.</div></div>
        <div className="flex gap-2">
          <button onClick={reset} disabled={!isDirty} className="text-xs px-3 py-2 border border-black/15 rounded-full hover:bg-black/5 disabled:opacity-40"><RotateCcw className="w-3 h-3 inline mr-1" /> Desfazer</button>
          <button onClick={save} disabled={!isDirty || saving} data-testid="kv-save" className="text-xs px-4 py-2 bg-black text-white rounded-full hover:bg-accent-orange disabled:opacity-40"><Save className="w-3 h-3 inline mr-1" /> {saving ? "Salvando…" : "Salvar"}</button>
        </div>
      </div>
      {err && <div className="bg-red-50 border border-red-200 text-red-700 text-xs p-3 rounded mb-3" data-testid="kv-error">{err}</div>}
      {loading ? <div className="text-sm text-neutral-500">Carregando…</div> : (
        <textarea
          value={value}
          onChange={(e) => setValue(e.target.value)}
          data-testid="kv-editor"
          spellCheck={false}
          className="w-full font-mono text-xs border border-black/15 rounded p-4 outline-none focus:border-black"
          style={{ minHeight: "60vh" }}
        />
      )}
    </div>
  );
}
