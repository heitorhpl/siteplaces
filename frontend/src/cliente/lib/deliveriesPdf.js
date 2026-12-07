import jsPDF from "jspdf";
import autoTable from "jspdf-autotable";

const ORANGE = [255, 94, 0];
const DARK = [17, 17, 17];

/** Relatório de Entregas em PDF: o que já foi entregue e o que está em produção. */
export function exportDeliveriesPdf(report) {
  const doc = new jsPDF({ unit: "pt", format: "a4" });
  const W = doc.internal.pageSize.getWidth();
  let y = 0;

  doc.setFillColor(...DARK);
  doc.rect(0, 0, W, 96, "F");
  doc.setFillColor(...ORANGE);
  doc.rect(0, 92, W, 4, "F");
  doc.setTextColor(255, 255, 255);
  doc.setFont("helvetica", "bold").setFontSize(20);
  doc.text("Relatório de Entregas", 40, 46);
  doc.setFont("helvetica", "normal").setFontSize(10);
  doc.setTextColor(200, 200, 200);
  doc.text(`${report.client || ""}${report.product ? ` · ${report.product}` : ""}`, 40, 64);
  doc.text(
    `Gerado em ${new Date(report.generated_at).toLocaleDateString("pt-BR")}${report.live ? "" : " · amostra de demonstração (ClickUp não conectado)"}`,
    40, 78
  );
  y = 124;

  doc.setTextColor(...DARK);
  doc.setFont("helvetica", "bold").setFontSize(11);
  doc.text("Panorama", 40, y);
  y += 10;

  autoTable(doc, {
    startY: y,
    head: [["Indicador", "Volume", "Leitura"]],
    body: (report.kpis || []).map((k) => [k.label, String(k.value), k.hint || "—"]),
    theme: "grid",
    headStyles: { fillColor: ORANGE, textColor: 0, fontStyle: "bold", fontSize: 9 },
    bodyStyles: { fontSize: 9, textColor: 40 },
    margin: { left: 40, right: 40 },
  });
  y = doc.lastAutoTable.finalY + 24;

  if ((report.by_front || []).length) {
    doc.setFont("helvetica", "bold").setFontSize(11);
    doc.text("Por frente de trabalho", 40, y);
    autoTable(doc, {
      startY: y + 10,
      head: [["Frente", "Total", "% do volume", "Entregue", "Em produção", "Na fila"]],
      body: report.by_front.map((f) => [
        f.name, String(f.value), `${String(f.pct).replace(".", ",")}%`,
        String(f.entregue), String(f.em_andamento), String(f.pendente),
      ]),
      theme: "striped",
      headStyles: { fillColor: DARK, textColor: 255, fontSize: 9 },
      bodyStyles: { fontSize: 9 },
      margin: { left: 40, right: 40 },
    });
    y = doc.lastAutoTable.finalY + 24;
  }

  if ((report.delivered || []).length) {
    doc.addPage();
    y = 50;
    doc.setFont("helvetica", "bold").setFontSize(13);
    doc.text("Tudo que já foi entregue", 40, y);
    autoTable(doc, {
      startY: y + 12,
      head: [["Entrega", "Frente", "Responsável", "Concluída em"]],
      body: report.delivered.map((t) => [
        t.name, t.front, t.assignee || "—",
        t.closed_at ? new Date(`${t.closed_at}T12:00:00`).toLocaleDateString("pt-BR") : "—",
      ]),
      theme: "grid",
      headStyles: { fillColor: [16, 122, 87], textColor: 255, fontSize: 9 },
      bodyStyles: { fontSize: 8.5 },
      columnStyles: { 0: { cellWidth: 240 } },
      margin: { left: 40, right: 40 },
    });
    y = doc.lastAutoTable.finalY + 24;
  }

  if ((report.in_progress || []).length) {
    if (y > 640) { doc.addPage(); y = 50; }
    doc.setFont("helvetica", "bold").setFontSize(13);
    doc.text("Em produção agora", 40, y);
    autoTable(doc, {
      startY: y + 12,
      head: [["Entrega", "Frente", "Responsável", "Previsão"]],
      body: report.in_progress.map((t) => [
        t.name, t.front, t.assignee || "—",
        t.due_at ? new Date(`${t.due_at}T12:00:00`).toLocaleDateString("pt-BR") : "a definir",
      ]),
      theme: "grid",
      headStyles: { fillColor: [180, 120, 0], textColor: 255, fontSize: 9 },
      bodyStyles: { fontSize: 8.5 },
      columnStyles: { 0: { cellWidth: 240 } },
      margin: { left: 40, right: 40 },
    });
  }

  const pages = doc.internal.getNumberOfPages();
  for (let i = 1; i <= pages; i++) {
    doc.setPage(i);
    doc.setFont("helvetica", "normal").setFontSize(8).setTextColor(130, 130, 130);
    doc.text(`Places · Relatório de Entregas · página ${i} de ${pages}`, 40, doc.internal.pageSize.getHeight() - 24);
  }

  doc.save(`relatorio-entregas-${(report.product || "places").toLowerCase().replace(/\s+/g, "-")}.pdf`);
}
