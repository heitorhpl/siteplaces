import React, { useCallback, useEffect, useMemo, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { toast } from "sonner";
import {
  Building2, Plus, X, Pencil, Trash2, Loader2, Layers, Banknote, Target,
  HardHat, Folder, CheckCircle2, CircleSlash, ExternalLink, Boxes,
} from "lucide-react";
import { Link } from "react-router-dom";
import { clientApi } from "../lib/api";
import Field from "../components/Field";
import ProductFilesDrawer from "../components/ProductFilesDrawer";

const SECTION_ICONS = { building: Building2, layers: Layers, banknote: Banknote, target: Target, "hard-hat": HardHat, folder: Folder };

/** Conta → Produtos: ficha completa do produto imobiliário, ativos e inativos. */
export default function Produtos() {
  const [sections, setSections] = useState([]);
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(null);
  const [saving, setSaving] = useState(false);
  const [tab, setTab] = useState("Ativo");
  const [repo, setRepo] = useState(null);
  const [cycles, setCycles] = useState({});

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [s, p, lc] = await Promise.all([
        clientApi.get("/intel/products/sheet"),
        clientApi.get("/intel/products"),
        clientApi.get("/contracts/lifecycle").catch(() => ({ data: { products: [] } })),
      ]);
      setSections(s.data.sections || []);
      setProducts(p.data || []);
      setCycles(Object.fromEntries((lc.data.products || []).map((r) => [r.product_id, r])));
    } catch {
      setProducts([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const list = useMemo(
    () => products.filter((p) => (p.status || "Ativo") === tab),
    [products, tab]
  );

  const save = async () => {
    if (!editing.name?.trim()) return toast.error("Dê um nome ao produto.");
    setSaving(true);
    try {
      if (editing.id) await clientApi.patch(`/intel/products/${editing.id}`, editing);
      else await clientApi.post("/intel/products", editing);
      toast.success("Ficha salva.");
      setEditing(null);
      load();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Não consegui salvar.");
    }
    setSaving(false);
  };

  const remove = async (p) => {
    if (!window.confirm(`Remover "${p.name}"? Os arquivos de inteligência dele saem do cálculo.`)) return;
    await clientApi.delete(`/intel/products/${p.id}`);
    toast.success("Produto removido.");
    load();
  };

  const toggleStatus = async (p) => {
    const next = (p.status || "Ativo") === "Ativo" ? "Inativo" : "Ativo";
    await clientApi.patch(`/intel/products/${p.id}`, { status: next });
    toast.success(`${p.name} marcado como ${next.toLowerCase()}.`);
    load();
  };

  const filled = (p) => {
    const keys = sections.flatMap((s) => s.fields.map((f) => f.key));
    const done = keys.filter((k) => {
      const v = p[k];
      return Array.isArray(v) ? v.length : v;
    }).length;
    return Math.round((100 * done) / Math.max(1, keys.length));
  };

  return (
    <div className="space-y-6" data-testid="cliente-produtos">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="text-[10px] uppercase tracking-widest font-semibold text-accent-orange flex items-center gap-1.5">
            <Building2 className="w-3 h-3" /> Conta
          </div>
          <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight text-white">Produtos</h1>
          <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl">
            A ficha completa de cada produto imobiliário. É ela que alimenta briefings, inteligência e relatórios —
            quanto mais preenchida, mais precisa fica a leitura. Tudo por seleção.
          </p>
        </div>
        <button onClick={() => setEditing({ status: "Ativo" })} data-testid="produto-novo"
          className="text-[11px] font-bold bg-accent-orange text-black px-4 py-2.5 rounded-full flex items-center gap-1.5">
          <Plus className="w-3.5 h-3.5" /> Novo produto
        </button>
      </header>

      <div className="flex gap-2">
        {["Ativo", "Inativo"].map((s) => (
          <button key={s} onClick={() => setTab(s)} data-testid={`produtos-tab-${s.toLowerCase()}`}
            className={`text-xs font-bold px-4 py-2 rounded-full border transition-colors ${
              tab === s ? "bg-accent-orange text-black border-accent-orange" : "border-white/15 text-neutral-300 hover:border-white/40"
            }`}>
            {s === "Ativo" ? "Ativos" : "Inativos"}
            <span className={`ml-1.5 ${tab === s ? "text-black/60" : "text-neutral-600"}`}>
              {products.filter((p) => (p.status || "Ativo") === s).length}
            </span>
          </button>
        ))}
      </div>

      {loading && <div className="grid sm:grid-cols-2 gap-4">{[0, 1].map((i) => <div key={i} className="h-40 rounded-2xl bg-white/[0.04] animate-pulse" />)}</div>}

      {!loading && (
        <div className="space-y-3" data-testid="produtos-lista">
          {list.map((p, i) => (
            <motion.article key={p.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }}
              data-testid={`produto-card-${p.id}`}
              className="border border-white/10 rounded-2xl bg-[#121212] p-5 hover:border-white/25 transition-colors">
              <div className="flex flex-wrap items-start gap-3">
                <div className="w-10 h-10 rounded-xl bg-accent-orange/10 border border-accent-orange/30 grid place-items-center shrink-0">
                  <Building2 className="w-5 h-5 text-accent-orange" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="font-display text-lg text-white tracking-tight">{p.name}</h3>
                    <span className={`text-[9px] font-bold uppercase tracking-widest px-2 py-0.5 rounded-full ${
                      (p.status || "Ativo") === "Ativo" ? "bg-emerald-400/15 text-emerald-400" : "bg-white/10 text-neutral-400"
                    }`}>{p.status || "Ativo"}</span>
                  </div>
                  <div className="text-[11px] text-neutral-500 flex flex-wrap gap-x-2 mt-0.5">
                    {[p.type, p.segment, p.stage, p.city, p.price_range].filter(Boolean).map((x, k) => (
                      <span key={k}>{k > 0 && <span className="mr-2">·</span>}{x}</span>
                    ))}
                  </div>
                  {(p.status || "Ativo") === "Ativo" && (
                    <div className="flex flex-wrap items-center gap-2 mt-2" data-testid={`produto-contrato-${p.id}`}>
                      {cycles[p.id]?.contract ? (
                        <>
                          <span className="text-[10px] uppercase tracking-widest px-2 py-0.5 rounded-full bg-white/8 text-neutral-300">
                            {cycles[p.id].contract.cycle}{cycles[p.id].contract.is_umbrella ? " · guarda-chuva" : ""}
                          </span>
                          {cycles[p.id].life?.pct != null && (
                            <span className="text-[10px] font-mono text-neutral-500">{cycles[p.id].life.pct}% do ciclo corrido</span>
                          )}
                          <Link to={`/cliente/financeiro?product=${p.id}`} data-testid={`produto-ver-contrato-${p.id}`}
                            className="text-[10px] uppercase tracking-widest text-accent-yellow hover:text-accent-orange">ver contrato →</Link>
                        </>
                      ) : (
                        <span className="text-[10px] uppercase tracking-widest text-neutral-600">sem contrato vinculado</span>
                      )}
                    </div>
                  )}
                  <div className="flex items-center gap-2 mt-2">
                    <div className="h-1.5 rounded-full bg-white/8 flex-1 max-w-[220px] overflow-hidden">
                      <div className="h-full bg-gradient-to-r from-accent-orange to-accent-yellow" style={{ width: `${filled(p)}%` }} />
                    </div>
                    <span className="text-[10px] font-mono text-neutral-500">ficha {filled(p)}% completa</span>
                  </div>
                </div>
                <div className="flex items-center gap-1 shrink-0 w-full sm:w-auto justify-end border-t border-white/5 sm:border-0 pt-2 sm:pt-0">
                  <button onClick={() => setRepo(p)} data-testid={`produto-repositorio-${p.id}`}
                    title="Repositório de arquivos do produto"
                    className="p-2 rounded-lg text-neutral-400 hover:text-accent-orange hover:bg-white/5">
                    <Boxes className="w-4 h-4" />
                  </button>
                  {p.drive_folder_url && (
                    <a href={p.drive_folder_url} target="_blank" rel="noopener noreferrer" title="Abrir pasta no Drive"
                      data-testid={`produto-drive-${p.id}`} className="p-2 rounded-lg text-neutral-400 hover:text-accent-yellow hover:bg-white/5">
                      <ExternalLink className="w-4 h-4" />
                    </a>
                  )}
                  <button onClick={() => toggleStatus(p)} data-testid={`produto-status-${p.id}`}
                    title={(p.status || "Ativo") === "Ativo" ? "Marcar como inativo" : "Reativar produto"}
                    className="p-2 rounded-lg text-neutral-400 hover:text-accent-orange hover:bg-white/5">
                    {(p.status || "Ativo") === "Ativo" ? <CircleSlash className="w-4 h-4" /> : <CheckCircle2 className="w-4 h-4" />}
                  </button>
                  <button onClick={() => setEditing({ status: "Ativo", ...p })} data-testid={`produto-editar-${p.id}`}
                    className="p-2 rounded-lg text-neutral-400 hover:text-accent-yellow hover:bg-white/5"><Pencil className="w-4 h-4" /></button>
                  <button onClick={() => remove(p)} data-testid={`produto-remover-${p.id}`}
                    className="p-2 rounded-lg text-neutral-400 hover:text-rose-400 hover:bg-white/5"><Trash2 className="w-4 h-4" /></button>
                </div>
              </div>
            </motion.article>
          ))}
          {!list.length && (
            <div className="border border-dashed border-white/15 rounded-2xl p-10 text-center" data-testid="produtos-vazio">
              <Building2 className="w-7 h-7 text-neutral-600 mx-auto mb-3" />
              <div className="font-display text-lg text-white">
                {tab === "Ativo" ? "Nenhum produto ativo" : "Nenhum produto inativo"}
              </div>
              <p className="text-xs text-neutral-400 mt-1.5">
                {tab === "Ativo" ? "Crie o primeiro produto para destravar inteligência, briefings e relatórios." : "Produtos encerrados aparecem aqui sem sumir do histórico."}
              </p>
            </div>
          )}
        </div>
      )}

      <AnimatePresence>
        {repo && <ProductFilesDrawer product={repo} onClose={() => setRepo(null)} />}
      </AnimatePresence>

      <AnimatePresence>
        {editing && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            className="fixed inset-0 z-[95] bg-black/80 backdrop-blur-sm flex items-end sm:items-center justify-center sm:p-6"
            onClick={() => setEditing(null)}>
            <motion.div initial={{ y: 40 }} animate={{ y: 0 }} exit={{ y: 40 }} onClick={(e) => e.stopPropagation()}
              data-testid="produto-ficha"
              className="bg-[#141414] border border-white/10 rounded-t-2xl sm:rounded-2xl w-full max-w-3xl max-h-[90vh] overflow-auto">
              <div className="sticky top-0 z-10 bg-[#141414] border-b border-white/10 px-5 py-4 flex items-center justify-between">
                <div>
                  <div className="text-[10px] uppercase tracking-widest text-accent-orange font-semibold">Ficha do produto</div>
                  <h3 className="font-display text-xl text-white">{editing.id ? editing.name : "Novo produto"}</h3>
                </div>
                <button onClick={() => setEditing(null)} data-testid="produto-ficha-fechar"
                  className="p-2 text-neutral-400 hover:text-white"><X className="w-5 h-5" /></button>
              </div>

              <div className="p-5 space-y-6">
                {sections.map((s) => {
                  const Icon = SECTION_ICONS[s.icon] || Layers;
                  return (
                    <section key={s.id} data-testid={`ficha-secao-${s.id}`}>
                      <div className="flex items-center gap-2 mb-3">
                        <Icon className="w-3.5 h-3.5 text-accent-yellow" />
                        <span className="text-[10px] uppercase tracking-widest font-bold text-neutral-400">{s.title}</span>
                        <div className="h-px bg-white/8 flex-1" />
                      </div>
                      <div className="grid sm:grid-cols-2 gap-3">
                        {s.fields.map((f) => (
                          <div key={f.key} className={f.type === "textarea" ? "sm:col-span-2" : ""}>
                            <Field field={f} value={editing[f.key]} onChange={(v) => setEditing((e) => ({ ...e, [f.key]: v }))}
                              testid={`ficha-campo-${f.key}`} />
                          </div>
                        ))}
                      </div>
                    </section>
                  );
                })}

                <button onClick={save} disabled={saving} data-testid="produto-salvar"
                  className="w-full text-sm font-bold bg-gradient-to-r from-accent-orange to-accent-yellow text-black py-3 rounded-full flex items-center justify-center gap-2">
                  {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : null} Salvar ficha
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
