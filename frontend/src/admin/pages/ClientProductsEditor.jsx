import React from "react";
import GenericAdminCRUD from "../components/GenericAdminCRUD";

export default function ClientProductsEditor() {
  return (
    <GenericAdminCRUD
      title="Produtos Imobiliários"
      subtitle="Ficha técnica de cada empreendimento do cliente. A ficha completíssima (lazer, público, pagamento, obra) o cliente preenche em Conta › Produtos — aqui ficam os campos operacionais, incluindo a pasta do Drive e a lista do ClickUp."
      path="client-products"
      fields={[
        { key: "client_id", label: "Cliente *", type: "clientSelect" },
        { key: "name", label: "Nome do Empreendimento *", type: "text" },
        { key: "developer", label: "Incorporadora", type: "text" },
        { key: "type", label: "Tipo (Vertical, Horizontal, Loteamento…)", type: "text" },
        { key: "vgv", label: "VGV (ex: R$ 180.000.000)", type: "text" },
        { key: "typologies", label: "Tipologias", type: "text" },
        { key: "sizes", label: "Metragens", type: "text" },
        { key: "city", label: "Cidade/UF", type: "text" },
        { key: "period", label: "Período", type: "text" },
        { key: "status", label: "Situação (Ativo / Inativo)", type: "text" },
        { key: "stage", label: "Momento comercial", type: "text" },
        { key: "drive_folder_url", label: "Pasta do Google Drive (link compartilhado)", type: "text", span: 2 },
        { key: "clickup_list_id", label: "Lista do ClickUp (ID) — Acompanhamento e Relatório de Entregas", type: "text", span: 2 },
        { key: "photo", label: "Foto (URL)", type: "text", span: 2 },
        { key: "description", label: "Descrição", type: "textarea", span: 2 },
      ]}
      columns={[
        { key: "name", label: "Produto" },
        { key: "status", label: "Situação", render: (it) => it.status || "Ativo" },
        { key: "developer", label: "Incorporadora" },
        { key: "type", label: "Tipo" },
        { key: "vgv", label: "VGV" },
        { key: "city", label: "Cidade" },
        { key: "client_id", label: "Cliente", render: (it, { clients }) => clients.find((c) => c.id === it.client_id)?.company || "—" },
      ]}
    />
  );
}
