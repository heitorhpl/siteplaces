import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  MonitorSmartphone, Building2, FileSignature, Stamp, Boxes, Landmark, BookOpen,
  Send, BrainCircuit, Users, AlertTriangle, ArrowUpRight, CalendarClock,
} from "lucide-react";
import { api } from "../lib/api";

const CARDS = [
  { key: "products_active", label: "Produtos ativos", icon: Building2, to: "/admin/client-products", hint: "ficha do empreendimento" },
  { key: "contracts_active", label: "Contratos vigentes", icon: FileSignature, to: "/admin/client-contracts", hint: "ciclo, boletos e notas" },
  { key: "approvals_pending", label: "Aprovações pendentes", icon: Stamp, to: "/admin/client-approvals", hint: "esperando o cliente" },
  { key: "product_files", label: "Arquivos de produto", icon: Boxes, to: "/admin/client-product-files", hint: "projeto, memorial, tabela" },
  { key: "governance", label: "Blocos de governança", icon: Landmark, to: "/admin/governance", hint: "SLA, regras, cultura" },
  { key: "publications", label: "Publicações exclusivas", icon: BookOpen, to: "/admin/publications", hint: "PDFs de mercado" },
  { key: "demands_open", label: "Demandas abertas", icon: Send, to: "/admin/client-demands", hint: "pedidos do cliente" },
  { key: "intel_sources", label: "Fontes de inteligência", icon: BrainCircuit, to: "/admin/intel-upload", hint: "planilhas e PDFs ativos" },
];

/** Hub do CMS: o que o cliente enxerga hoje e o que ainda falta alimentar. */
export default function ClientAreaHub() {
  const [clients, setClients] = useState([]);
  const [clientId, setClientId] = useState("");
  const [data, setData] = useState(null);
  const [tree, setTree] = useState(null);

  useEffect(() => {
    api.get("/admin/clients-auth").then(({ data }) => {
      const owners = (data || []).filter((c) => !c.parent_client_id);
      setClients(owners);
      if (owners.length === 1) setClientId(owners[0].id);
    }).catch(() => {});
  }, []);

  const load = useCallback(() => {
    if (!clientId) return setData(null);
    api.get("/admin/client-area-overview", { params: { client_id: clientId } })
      .then(({ data }) => setData(data)).catch(() => setData(null));
    api.get("/admin/client-hierarchy", { params: { client_id: clientId } })
      .then(({ data }) => setTree(data)).catch(() => setTree(null));
  }, [clientId]);

  useEffect(() => { load(); }, [load]);

  const pending = data?.pending || {};
  const alerts = [
    ...(pending.products_without_contract || []).map((n) => ({ t: "Produto ativo sem contrato que o cubra", d: n, to: "/admin/client-contracts" })),
    ...(pending.contracts_expiring || []).map((c) => ({ t: "Contrato na reta final", d: `${c.cycle} termina em ${c.days_left} dias (${c.end_date})`, to: "/admin/client-contracts" })),
    ...(pending.products_without_files || []).map((n) => ({ t: "Produto sem nenhum arquivo no repositório", d: n, to: "/admin/client-product-files" })),
    ...(pending.clickup_unsynced ? [{ t: "Demandas que não viraram tarefa no ClickUp", d: `${pending.clickup_unsynced} demanda(s) — confira o token em Integrações`, to: "/admin/client-integrations" }] : []),
  ];

  return (
    <div data-testid="admin-client-hub">
      <div className="flex items-center gap-3 mb-2">
        <MonitorSmartphone className="w-6 h-6 text-accent-orange" />
        <h1 className="font-display text-4xl">Área do Cliente — Atualização</h1>
      </div>
      <p className="text-sm text-neutral-500 mb-6 max-w-3xl">
        O retrato do que cada cliente vê no portal agora: produtos, contratos, aprovações, governança e inteligência.
        Os alertas apontam o que está faltando alimentar — produto e contrato são coisas distintas, e aqui você vê se
        estão amarrados.
      </p>

      <div className="mb-6 max-w-md">
        <label className="text-xs text-neutral-500">Cliente</label>
        <select value={clientId} onChange={(e) => setClientId(e.target.value)} data-testid="hub-client"
          className="w-full border border-black/15 px-3 py-2 rounded text-sm">
          <option value="">— selecione —</option>
          {clients.map((c) => <option key={c.id} value={c.id}>{c.company || c.name} — {c.email}</option>)}
        </select>
      </div>

      {data && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-6" data-testid="hub-cards">
            {CARDS.map((c) => (
              <Link key={c.key} to={c.to} data-testid={`hub-card-${c.key}`}
                className="group border border-black/10 rounded-xl p-4 hover:border-accent-orange transition-colors">
                <div className="flex items-start justify-between">
                  <c.icon className="w-4 h-4 text-accent-orange" />
                  <ArrowUpRight className="w-3.5 h-3.5 text-neutral-300 group-hover:text-accent-orange transition-colors" />
                </div>
                <div className="font-display text-3xl mt-2">{data.counts[c.key] ?? 0}</div>
                <div className="text-xs font-semibold">{c.label}</div>
                <div className="text-[10px] text-neutral-500">{c.hint}</div>
              </Link>
            ))}
          </div>

          <div className="grid md:grid-cols-2 gap-4">
            <section className="border border-black/10 rounded-xl p-5" data-testid="hub-alerts">
              <div className="flex items-center gap-2 mb-3">
                <AlertTriangle className={`w-4 h-4 ${alerts.length ? "text-amber-500" : "text-emerald-500"}`} />
                <span className="text-xs uppercase tracking-widest font-semibold text-neutral-600">
                  Pendências ({alerts.length})
                </span>
              </div>
              <div className="space-y-2">
                {alerts.map((a, i) => (
                  <Link key={i} to={a.to} className="block border border-black/10 rounded-lg px-3 py-2 hover:border-accent-orange transition-colors">
                    <div className="text-xs font-semibold">{a.t}</div>
                    <div className="text-[11px] text-neutral-500">{a.d}</div>
                  </Link>
                ))}
                {!alerts.length && <div className="text-sm text-neutral-500">Tudo amarrado: produtos com contrato, repositórios com arquivo e demandas sincronizadas.</div>}
              </div>
            </section>

            <section className="border border-black/10 rounded-xl p-5">
              <div className="flex items-center gap-2 mb-3">
                <Users className="w-4 h-4 text-accent-orange" />
                <span className="text-xs uppercase tracking-widest font-semibold text-neutral-600">Conta</span>
              </div>
              <ul className="text-sm space-y-1.5">
                <li className="flex justify-between"><span className="text-neutral-500">Usuários com acesso</span>
                  <b>{data.counts.account_users}</b></li>
                <li className="flex justify-between"><span className="text-neutral-500">Produtos cadastrados</span>
                  <b>{data.counts.products_total}</b></li>
                <li className="flex justify-between"><span className="text-neutral-500">Contratos no histórico</span>
                  <b>{data.counts.contracts}</b></li>
                <li className="flex justify-between"><span className="text-neutral-500">Aprovações já decididas</span>
                  <b>{(data.counts.approvals_total || 0) - (data.counts.approvals_pending || 0)}</b></li>
                <li className="flex justify-between"><span className="text-neutral-500">Demandas no histórico</span>
                  <b>{data.counts.demands_total}</b></li>
              </ul>
              <div className="mt-4 flex flex-wrap gap-2">
                <Link to="/admin/clients-auth" className="text-xs border border-black/15 px-3 py-1.5 rounded-full hover:border-accent-orange">
                  Gerenciar usuários da conta
                </Link>
                <Link to="/admin/client-integrations" className="text-xs border border-black/15 px-3 py-1.5 rounded-full hover:border-accent-orange flex items-center gap-1">
                  <CalendarClock className="w-3 h-3" /> Integrações
                </Link>
              </div>
            </section>
          </div>

          <section className="border border-black/10 rounded-xl p-5 mt-4" data-testid="hub-tree">
            <div className="text-xs uppercase tracking-widest font-semibold text-neutral-600 mb-1">Estrutura da conta</div>
            <p className="text-xs text-neutral-500 mb-3">
              Empresa → produtos → contratos e seus ciclos → campanhas, projetos e ações. É esta árvore que o cliente
              vê em Conta → Estrutura da Conta, e é por ela que demandas e aprovações se amarram.
            </p>
            {tree && (
              <div className="space-y-3">
                {tree.products.map((p) => (
                  <div key={p.id} className="border-l-2 border-black/10 pl-3" data-testid={`hub-tree-produto-${p.id}`}>
                    <div className="text-sm font-semibold">
                      {p.name} <span className="text-xs text-neutral-500">· {p.status} · {p.cycles_total} contrato(s)</span>
                    </div>
                    {p.contracts.map((c) => (
                      <div key={c.id} className="ml-4 mt-1">
                        <div className="text-xs">
                          ↳ <b>{c.cycle}</b> {c.number && <span className="font-mono text-neutral-500">{c.number}</span>}
                          <span className="text-neutral-500"> · {c.status} · {c.start_date} → {c.end_date}</span>
                          {c.is_umbrella && <span className="text-neutral-400"> · guarda-chuva</span>}
                        </div>
                        <div className="ml-5 text-[11px] text-neutral-600">
                          {c.campaigns.length
                            ? c.campaigns.map((cp) => `${cp.kind}: ${cp.name}`).join(" · ")
                            : "sem campanha, projeto ou ação neste ciclo"}
                        </div>
                      </div>
                    ))}
                    {!p.contracts.length && <div className="ml-4 text-[11px] text-amber-600">sem contrato vinculado</div>}
                    {p.campaigns_unlinked?.length > 0 && (
                      <div className="ml-4 text-[11px] text-neutral-500">
                        soltas no produto: {p.campaigns_unlinked.map((cp) => cp.name).join(" · ")}
                      </div>
                    )}
                  </div>
                ))}
                {tree.institutional_contracts?.length > 0 && (
                  <div className="border-l-2 border-black/10 pl-3">
                    <div className="text-sm font-semibold">Contratos institucionais</div>
                    {tree.institutional_contracts.map((c) => (
                      <div key={c.id} className="ml-4 text-xs">↳ {c.cycle} · {c.status} · {c.start_date} → {c.end_date}</div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </section>

          <section className="border border-black/10 rounded-xl p-5 mt-4">
            <div className="text-xs uppercase tracking-widest font-semibold text-neutral-600 mb-3">Governança por seção</div>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              {[["apresentacoes", "Apresentações"], ["sla", "SLA"], ["regras", "Regras operacionais"], ["cultura", "Cultura"]].map(([id, label]) => (
                <div key={id} className="border border-black/10 rounded-lg p-3" data-testid={`hub-gov-${id}`}>
                  <div className="font-display text-2xl">{data.governance_by_section?.[id] || 0}</div>
                  <div className="text-[11px] text-neutral-500">{label}</div>
                </div>
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
