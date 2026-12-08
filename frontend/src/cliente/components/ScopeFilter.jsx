import React, { useEffect, useMemo, useState } from "react";
import { clientApi } from "../lib/api";

const SEL = "w-full bg-black/40 border border-white/12 rounded-lg px-3 py-2 text-xs text-white focus:border-accent-orange outline-none disabled:opacity-40";

/** Filtro de escopo: produto → contrato (ciclo) → campanha + período. */
export default function ScopeFilter({ value, onChange, testid = "scope" }) {
  const [tree, setTree] = useState(null);

  useEffect(() => {
    clientApi.get("/hierarchy").then(({ data }) => setTree(data)).catch(() => setTree(null));
  }, []);

  const contracts = useMemo(() => {
    if (!tree) return [];
    if (!value.product_id) return tree.institutional_contracts || [];
    return tree.products.find((p) => p.id === value.product_id)?.contracts || [];
  }, [tree, value.product_id]);

  const campaigns = useMemo(() => {
    if (!tree) return [];
    if (value.contract_id) return contracts.find((c) => c.id === value.contract_id)?.campaigns || [];
    if (value.product_id) {
      const p = tree.products.find((x) => x.id === value.product_id);
      return [...(p?.contracts || []).flatMap((c) => c.campaigns || []), ...(p?.campaigns_unlinked || [])];
    }
    return [];
  }, [tree, contracts, value.contract_id, value.product_id]);

  const set = (patch) => onChange({ ...value, ...patch });

  return (
    <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-2.5 border border-white/10 rounded-2xl p-4 bg-white/[0.02]" data-testid={`${testid}-filter`}>
      <label className="block">
        <span className="text-[9px] uppercase tracking-[0.16em] text-neutral-500">Produto</span>
        <select value={value.product_id || ""} data-testid={`${testid}-produto`} className={SEL}
          onChange={(e) => set({ product_id: e.target.value, contract_id: "", campaign_id: "" })}>
          <option value="">Toda a carteira</option>
          {(tree?.products || []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
      </label>
      <label className="block">
        <span className="text-[9px] uppercase tracking-[0.16em] text-neutral-500">Contrato / ciclo</span>
        <select value={value.contract_id || ""} data-testid={`${testid}-contrato`} className={SEL}
          onChange={(e) => set({ contract_id: e.target.value, campaign_id: "" })}>
          <option value="">Todos os ciclos</option>
          {contracts.map((c) => <option key={c.id} value={c.id}>{c.cycle}{c.number ? ` · ${c.number}` : ""}</option>)}
        </select>
      </label>
      <label className="block">
        <span className="text-[9px] uppercase tracking-[0.16em] text-neutral-500">Campanha / projeto</span>
        <select value={value.campaign_id || ""} data-testid={`${testid}-campanha`} className={SEL}
          disabled={!campaigns.length} onChange={(e) => set({ campaign_id: e.target.value })}>
          <option value="">{campaigns.length ? "Todas" : "— nenhuma —"}</option>
          {campaigns.map((c) => <option key={c.id} value={c.id}>{c.kind}: {c.name}</option>)}
        </select>
      </label>
      <label className="block">
        <span className="text-[9px] uppercase tracking-[0.16em] text-neutral-500">De</span>
        <input type="month" value={value.frm || ""} data-testid={`${testid}-de`} className={SEL}
          onChange={(e) => set({ frm: e.target.value })} />
      </label>
      <label className="block">
        <span className="text-[9px] uppercase tracking-[0.16em] text-neutral-500">Até</span>
        <input type="month" value={value.to || ""} data-testid={`${testid}-ate`} className={SEL}
          onChange={(e) => set({ to: e.target.value })} />
      </label>
    </div>
  );
}
