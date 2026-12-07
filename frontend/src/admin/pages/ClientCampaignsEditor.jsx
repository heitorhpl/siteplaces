import React from "react";
import GenericAdminCRUD from "../components/GenericAdminCRUD";

export default function ClientCampaignsEditor() {
  return (
    <GenericAdminCRUD
      title="Campanhas, Projetos e Ações"
      subtitle="Dentro de cada contrato (e do seu ciclo) ficam as campanhas, projetos e ações do produto. Sem contrato amarrado, a campanha fica solta no produto."
      path="client-campaigns"
      fields={[
        { key: "client_id", label: "Cliente *", type: "clientSelect" },
        { key: "product_id", label: "Produto *", type: "productSelect" },
        { key: "contract_id", label: "Contrato / ciclo", type: "contractSelect" },
        { key: "kind", label: "Tipo", type: "select", options: [
          { value: "Campanha", label: "Campanha" },
          { value: "Projeto", label: "Projeto" },
          { value: "Ação", label: "Ação" },
        ]},
        { key: "name", label: "Nome *", type: "text" },
        { key: "period", label: "Período (ex: Jan/2025 - Jun/2025)", type: "text" },
        { key: "status", label: "Status", type: "select", options: [
          { value: "planejamento", label: "Em planejamento" },
          { value: "ativa", label: "Ativa" },
          { value: "encerrada", label: "Encerrada" },
        ]},
        { key: "description", label: "Descrição", type: "textarea", span: 2 },
      ]}
      columns={[
        { key: "name", label: "Nome" },
        { key: "kind", label: "Tipo", render: (it) => it.kind || "Campanha" },
        { key: "product_id", label: "Produto", render: (it, { products }) => products.find((p) => p.id === it.product_id)?.name || "—" },
        { key: "period", label: "Período" },
        { key: "status", label: "Status" },
      ]}
    />
  );
}
