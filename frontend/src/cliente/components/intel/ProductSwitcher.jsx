import React, { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { toast } from "sonner";
import { Building2, Plus, X, Pencil, Trash2, Loader2 } from "lucide-react";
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
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!form) return undefined;
    const onKey = (e) => { if (e.key === "Escape") setForm(null); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [form]);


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
      <div className="flex items-center justify-between gap-3 mb-2">
        <div className="flex items-center gap-2">
          <Building2 className="w-3.5 h-3.5 text-accent-orange" />
          <span className="text-[10px] uppercase tracking-widest font-semibold text-neutral-400">
            Produtos {products.length > 0 && <span className="text-neutral-600">· {products.length} cadastrado(s)</span>}
          </span>
        </div>
        <button onClick={() => setForm({ ...EMPTY })} data-testid="product-new"
          className="text-[11px] font-bold bg-accent-orange text-black px-3.5 py-2 rounded-full flex items-center gap-1.5">
          <Plus className="w-3.5 h-3.5" /> Novo produto
        </button>
      </div>

      {loading ? (
        <div className="space-y-2">{[0, 1].map((i) => <div key={i} className="h-20 rounded-2xl bg-white/[0.04] animate-pulse" />)}</div>
      ) : (
        <div className="space-y-2" data-testid="product-list">
          {products.map((p, i) => {
            const on = p.id === productId;
            return (
              <motion.div key={p.id} layout initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.04 }}
                onClick={() => onSelect(p.id)}
                data-testid={`product-select-${p.id}`}
                className={`group cursor-pointer border rounded-2xl p-4 transition-all ${
                  on ? "border-accent-orange bg-accent-orange/[0.08] shadow-[0_0_0_1px_rgba(255,94,0,0.25)]"
                     : "border-white/10 bg-[#121212] hover:border-white/30"
                }`}>
                <div className="flex items-center gap-3">
                  <div className={`w-9 h-9 rounded-xl grid place-items-center shrink-0 border ${
                    on ? "bg-accent-orange/15 border-accent-orange/40" : "bg-white/[0.03] border-white/10"
                  }`}>
                    <Building2 className={`w-4 h-4 ${on ? "text-accent-orange" : "text-neutral-500"}`} />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className={`font-display text-base sm:text-lg tracking-tight truncate ${on ? "text-white" : "text-neutral-300"}`}>
                        {p.name}
                      </span>
                      {on && (
                        <span className="text-[9px] font-bold uppercase tracking-widest bg-accent-orange text-black px-2 py-0.5 rounded-full shrink-0">
                          em análise
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] text-neutral-500 flex flex-wrap gap-x-2 mt-0.5">
                      {p.type && <span>{p.type}</span>}
                      {p.stage && <><span>·</span><span>{STAGE_LABEL[p.stage] || p.stage}</span></>}
                      {p.city && <><span>·</span><span>{p.city}</span></>}
                      {p.typologies && <><span>·</span><span>{p.typologies}</span></>}
                      {p.vgv ? <><span>·</span><span>VGV {p.vgv}</span></> : null}
                      <span>·</span>
                      <span className={on ? "text-accent-yellow" : "text-neutral-500"}>
                        {p.sources || 0} fonte(s) · {p.research || 0} pesquisa(s)
                      </span>
                    </div>
                  </div>
                  <div className="flex items-center gap-1 shrink-0 opacity-0 group-hover:opacity-100 transition-opacity">
                    <button onClick={(e) => { e.stopPropagation(); setForm({ ...EMPTY, ...p }); }}
                      data-testid={`product-edit-${p.id}`} title="Editar produto"
                      className="p-2 rounded-lg text-neutral-400 hover:text-accent-yellow hover:bg-white/5">
                      <Pencil className="w-3.5 h-3.5" />
                    </button>
                    <button onClick={(e) => { e.stopPropagation(); remove(p); }}
                      data-testid={`product-remove-${p.id}`} title="Remover produto"
                      className="p-2 rounded-lg text-neutral-400 hover:text-rose-400 hover:bg-white/5">
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              </motion.div>
            );
          })}
          {!products.length && (
            <div className="border border-dashed border-white/15 rounded-2xl p-6 text-center">
              <div className="text-sm text-neutral-400">Nenhum produto cadastrado ainda.</div>
            </div>
          )}
        </div>
      )}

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
