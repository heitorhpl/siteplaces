import React from "react";
import { motion } from "framer-motion";
import { Link } from "react-router-dom";
import { Building2, Plus, Pencil, Layers } from "lucide-react";

const STAGE_LABEL = {
  pre_lancamento: "Pré-lançamento",
  lancamento: "Lançamento",
  vendas: "Vendas em andamento",
  remanescente: "Remanescente",
  entregue: "Entregue",
};

/**
 * Produtos empilhados: o selecionado comanda todo o conteúdo abaixo
 * (dashboards, funil, insights, pesquisas e relatórios). A ficha completa
 * mora em Conta › Produtos.
 */
export default function ProductSwitcher({ products, productId, onSelect, loading }) {
  const actives = products.filter((p) => (p.status || "Ativo") === "Ativo");
  const list = actives.length ? actives : products;

  return (
    <div data-testid="product-switcher">
      <div className="flex items-center justify-between gap-3 mb-2">
        <div className="flex items-center gap-2">
          <Building2 className="w-3.5 h-3.5 text-accent-orange" />
          <span className="text-[10px] uppercase tracking-widest font-semibold text-neutral-400">
            Produtos {list.length > 0 && <span className="text-neutral-600">· {list.length} ativo(s)</span>}
          </span>
        </div>
        <Link to="/cliente/produtos" data-testid="product-new"
          className="text-[11px] font-bold bg-accent-orange text-black px-3.5 py-2 rounded-full flex items-center gap-1.5">
          <Plus className="w-3.5 h-3.5" /> Novo produto
        </Link>
      </div>

      {loading ? (
        <div className="space-y-2">{[0, 1].map((i) => <div key={i} className="h-20 rounded-2xl bg-white/[0.04] animate-pulse" />)}</div>
      ) : (
        <div className="space-y-2" data-testid="product-list">
          {list.map((p, i) => {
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
                    <Layers className={`w-4 h-4 ${on ? "text-accent-orange" : "text-neutral-500"}`} />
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
                      {[p.type, STAGE_LABEL[p.stage] || p.stage, p.city, p.typologies, p.vgv && `VGV ${p.vgv}`]
                        .filter(Boolean)
                        .map((x, k) => <span key={k}>{k > 0 && <span className="mr-2">·</span>}{x}</span>)}
                      <span>·</span>
                      <span className={on ? "text-accent-yellow" : "text-neutral-500"}>
                        {p.sources || 0} fonte(s) · {p.research || 0} pesquisa(s)
                      </span>
                    </div>
                  </div>
                  <Link to="/cliente/produtos" onClick={(e) => e.stopPropagation()}
                    data-testid={`product-edit-${p.id}`} title="Abrir ficha completa"
                    className="p-2 rounded-lg text-neutral-400 hover:text-accent-yellow hover:bg-white/5 opacity-0 group-hover:opacity-100 transition-opacity shrink-0">
                    <Pencil className="w-3.5 h-3.5" />
                  </Link>
                </div>
              </motion.div>
            );
          })}
          {!list.length && (
            <Link to="/cliente/produtos" data-testid="product-empty"
              className="block border border-dashed border-accent-orange/40 rounded-2xl p-6 text-center hover:bg-accent-orange/[0.04]">
              <div className="text-sm text-neutral-300">Nenhum produto cadastrado — comece pela ficha do produto.</div>
            </Link>
          )}
        </div>
      )}
    </div>
  );
}
