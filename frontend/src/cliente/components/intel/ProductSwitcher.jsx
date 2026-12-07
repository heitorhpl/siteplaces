import React, { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { toast } from "sonner";
import { Building2, Plus, X, Pencil, Trash2, Loader2, ChevronDown, Layers } from "lucide-react";
import { clientApi } from "../../lib/api";

const STAGE_LABEL = {
  pre_lancamento: "Pré-lançamento",
  lancamento: "Lançamento",
  vendas: "Vendas em andamento",
  remanescente: "Remanescente",
  entregue: "Entregue",
};

const EMPTY = { name: "", type: "Vertical Residencial", stage: "lancamento", city: "", typologies: "", sizes: "", vgv: "", period: "", notes: "" };

/**
 * ProductSwitcher — o produto define tudo. Cada empreendimento tem o seu pool
 * de arquivos, o seu funil, os seus insights e as suas pesquisas; trocar aqui
 * troca a plataforma inteira de contexto.
 */
export default function ProductSwitcher({ products, productId, onSelect, onChanged, loading }) {
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!form) return undefined;
    const onKey = (e) => { if (e.key === "Escape") setForm(null); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [form]);

  const active = products.find((p) => p.id === productId);

  const save = async () => {
    if (!form.name?.trim()) return toast.error("Dê um nome ao produto.");
    setSaving(true);
    try {
      if (form.id) {
        await clientApi.patch(`/intel/products/${form.id}`, form);
        toast.success("Produto atualizado.");
      } else {
        const { data } = await clientApi.post("/intel/products", form);
        onSelect(data.id);
        toast.success(`${data.name} criado. Agora suba os arquivos deste produto.`);
      }
      setForm(null);
      onChanged?.();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Não consegui salvar o produto.");
    }
    setSaving(false);
  };

  const remove = async (p) => {
    if (!window.confirm(`Remover "${p.name}"? Os arquivos deste produto saem do cálculo.`)) return;
    try {
      await clientApi.delete(`/intel/products/${p.id}`);
      toast.success("Produto removido.");
      onChanged?.();
    } catch {
      toast.error("Não consegui remover este produto.");
    }
  };

  return (
    <div className="relative" data-testid="product-switcher">
      <div className="border border-white/10 rounded-2xl bg-[#121212] p-4 sm:p-5">
        <div className="flex flex-wrap items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-accent-orange/10 border border-accent-orange/30 grid place-items-center shrink-0">
            <Building2 className="w-5 h-5 text-accent-orange" />
          </div>
          <div className="min-w-0 flex-1 basis-[60%]">
            <div className="text-[10px] uppercase tracking-widest font-semibold text-neutral-500">Produto em análise</div>
            {loading ? (
              <div className="h-6 w-48 mt-1 rounded bg-white/5 animate-pulse" />
            ) : active ? (
              <button onClick={() => setOpen((s) => !s)} data-testid="product-switcher-toggle"
                className="flex items-center gap-2 group">
                <span className="font-display text-lg sm:text-xl text-white tracking-tight">{active.name}</span>
                <ChevronDown className={`w-4 h-4 text-neutral-400 group-hover:text-accent-orange transition-transform ${open ? "rotate-180" : ""}`} />
              </button>
            ) : (
              <div className="font-display text-lg text-neutral-400">Nenhum produto definido</div>
            )}
            {active && (
              <div className="text-[11px] text-neutral-500 flex flex-wrap gap-x-2 mt-0.5">
                {active.type && <span>{active.type}</span>}
                {active.stage && <><span>·</span><span>{STAGE_LABEL[active.stage] || active.stage}</span></>}
                {active.city && <><span>·</span><span>{active.city}</span></>}
                {active.typologies && <><span>·</span><span>{active.typologies}</span></>}
                {active.vgv ? <><span>·</span><span>VGV {active.vgv}</span></> : null}
                <span>·</span>
                <span className="text-accent-yellow">{active.sources || 0} fonte(s) ativa(s)</span>
              </div>
            )}
          </div>
          <div className="flex items-center gap-2 basis-full sm:basis-auto justify-end">
            {active && (
              <button onClick={() => setForm({ ...EMPTY, ...active })} data-testid="product-edit"
                className="p-2 rounded-lg text-neutral-400 hover:text-accent-yellow hover:bg-white/5" title="Editar produto">
                <Pencil className="w-4 h-4" />
              </button>
            )}
            <button onClick={() => setForm({ ...EMPTY })} data-testid="product-new"
              className="text-[11px] font-bold bg-accent-orange text-black px-3.5 py-2 rounded-full flex items-center gap-1.5">
              <Plus className="w-3.5 h-3.5" /> Novo produto
            </button>
          </div>
        </div>

        <AnimatePresence>
          {open && products.length > 0 && (
            <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }}
              className="overflow-hidden" data-testid="product-list">
              <div className="mt-4 pt-4 border-t border-white/8 grid sm:grid-cols-2 lg:grid-cols-3 gap-2">
                {products.map((p) => (
                  <div key={p.id}
                    className={`border rounded-xl p-3 transition-all ${p.id === productId ? "border-accent-orange/60 bg-accent-orange/[0.07]" : "border-white/10 bg-white/[0.02] hover:border-white/30"}`}>
                    <button onClick={() => { onSelect(p.id); setOpen(false); }} data-testid={`product-select-${p.id}`}
                      className="text-left w-full">
                      <div className="flex items-center gap-2">
                        <Layers className={`w-3.5 h-3.5 shrink-0 ${p.id === productId ? "text-accent-orange" : "text-neutral-500"}`} />
                        <span className="text-sm font-semibold text-white truncate">{p.name}</span>
                      </div>
                      <div className="text-[10px] font-mono text-neutral-500 mt-1">
                        {[p.type, STAGE_LABEL[p.stage]].filter(Boolean).join(" · ") || "produto"} · {p.sources || 0} fonte(s) · {p.research || 0} pesquisa(s)
                      </div>
                    </button>
                    <div className="flex gap-1 mt-2">
                      <button onClick={() => setForm({ ...EMPTY, ...p })} data-testid={`product-edit-${p.id}`}
                        className="text-[10px] text-neutral-400 hover:text-accent-yellow px-1.5 py-1">Editar</button>
                      <button onClick={() => remove(p)} data-testid={`product-remove-${p.id}`}
                        className="text-[10px] text-neutral-400 hover:text-rose-400 px-1.5 py-1 flex items-center gap-1">
                        <Trash2 className="w-3 h-3" /> Remover
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <AnimatePresence>
        {form && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            className="fixed inset-0 z-[95] bg-black/80 backdrop-blur-sm flex items-end sm:items-center justify-center p-0 sm:p-6"
            onClick={() => setForm(null)}>
            <motion.div initial={{ y: 40 }} animate={{ y: 0 }} exit={{ y: 40 }} onClick={(e) => e.stopPropagation()}
              data-testid="product-form"
              className="bg-[#141414] border border-white/10 rounded-t-2xl sm:rounded-2xl w-full max-w-xl max-h-[88vh] overflow-auto">
              <div className="sticky top-0 bg-[#141414] border-b border-white/10 px-5 py-4 flex items-center justify-between">
                <div>
                  <div className="text-[10px] uppercase tracking-widest text-accent-orange font-semibold">Produto</div>
                  <h3 className="font-display text-xl text-white">{form.id ? "Editar produto" : "Novo produto"}</h3>
                </div>
                <button onClick={() => setForm(null)} className="p-2 text-neutral-400 hover:text-white"><X className="w-5 h-5" /></button>
              </div>
              <div className="p-5 space-y-3">
                <Field label="Nome do produto">
                  <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })}
                    placeholder="Ex: Residencial Jardim Europa" data-testid="product-input-name" className={INPUT} />
                </Field>
                <div className="grid sm:grid-cols-2 gap-3">
                  <Field label="Tipo de produto">
                    <input value={form.type || ""} onChange={(e) => setForm({ ...form, type: e.target.value })}
                      placeholder="Vertical Residencial" className={INPUT} data-testid="product-input-type" />
                  </Field>
                  <Field label="Momento">
                    <select value={form.stage} onChange={(e) => setForm({ ...form, stage: e.target.value })} className={INPUT} data-testid="product-input-stage">
                      {Object.entries(STAGE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                    </select>
                  </Field>
                  <Field label="Cidade / UF">
                    <input value={form.city || ""} onChange={(e) => setForm({ ...form, city: e.target.value })} placeholder="Goiânia/GO" className={INPUT} />
                  </Field>
                  <Field label="Período">
                    <input value={form.period || ""} onChange={(e) => setForm({ ...form, period: e.target.value })} placeholder="2026 - 2029" className={INPUT} />
                  </Field>
                  <Field label="Tipologias">
                    <input value={form.typologies || ""} onChange={(e) => setForm({ ...form, typologies: e.target.value })} placeholder="2 e 3 quartos" className={INPUT} />
                  </Field>
                  <Field label="Metragens">
                    <input value={form.sizes || ""} onChange={(e) => setForm({ ...form, sizes: e.target.value })} placeholder="62m² a 94m²" className={INPUT} />
                  </Field>
                  <Field label="VGV">
                    <input value={form.vgv || ""} onChange={(e) => setForm({ ...form, vgv: e.target.value })} placeholder="R$ 180.000.000" className={INPUT} />
                  </Field>
                </div>
                <Field label="Observações">
                  <textarea value={form.notes || ""} onChange={(e) => setForm({ ...form, notes: e.target.value })} rows={2}
                    placeholder="Diferenciais, público-alvo definido no briefing, meta de vendas…" className={INPUT} />
                </Field>
                <button onClick={save} disabled={saving} data-testid="product-save"
                  className="w-full text-sm font-bold bg-gradient-to-r from-accent-orange to-accent-yellow text-black py-3 rounded-full flex items-center justify-center gap-2">
                  {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : null} {form.id ? "Salvar alterações" : "Criar produto"}
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

const INPUT = "w-full bg-black/40 border border-white/12 rounded-lg px-3 py-2.5 text-sm text-white placeholder:text-neutral-600 focus:border-accent-orange outline-none transition-colors";

function Field({ label, children }) {
  return (
    <label className="block">
      <span className="text-[10px] uppercase tracking-widest font-semibold text-neutral-500">{label}</span>
      <div className="mt-1">{children}</div>
    </label>
  );
}
