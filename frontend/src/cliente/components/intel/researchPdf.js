import jsPDF from "jspdf";
import autoTable from "jspdf-autotable";

const ORANGE = [255, 94, 0];
const DARK = [17, 17, 17];

/** PDF da Leitura de Pesquisa — inclui as conjecturas que o material não fez. */
export async function buildResearchPdf(r, filename) {
  const doc = new jsPDF({ unit: "pt", format: "a4" });
  const W = doc.internal.pageSize.getWidth();
  const H = doc.internal.pageSize.getHeight();
  const M = 40;
  let y = 0;

  doc.setFillColor(...DARK);
  doc.rect(0, 0, W, 100, "F");
  doc.setTextColor(255, 255, 255);
  doc.setFont("helvetica", "bold");
  doc.setFontSize(22);
  doc.text("places.", M, 44);
  doc.setFillColor(...ORANGE);
  doc.circle(M + 74, 38, 3.5, "F");
  doc.setFontSize(10);
  doc.setFont("helvetica", "normal");
  doc.setTextColor(200, 200, 200);
  doc.text("Leitura de Pesquisa", M, 64);
  doc.setFontSize(9);
  doc.text(`${r.title || filename} · ${r.source_guess || "origem não identificada"} · ${new Date().toLocaleDateString("pt-BR")}`, M, 82);
  y = 126;

  const para = (text, size = 10, bold = false, color = [30, 30, 30]) => {
    if (!text) return;
    doc.setFont("helvetica", bold ? "bold" : "normal");
    doc.setFontSize(size);
    doc.setTextColor(...color);
    const lines = doc.splitTextToSize(String(text), W - M * 2);
    if (y + lines.length * (size + 3) > H - M) { doc.addPage(); y = M; }
    doc.text(lines, M, y);
    y += lines.length * (size + 3) + 8;
  };

  para(r.headline, 13, true);
  para(r.executive_summary);

  if (r.methodology) {
    autoTable(doc, {
      startY: y,
      head: [["Metodologia", "Detalhe"]],
      body: [["Amostra", r.methodology.sample || "—"], ["Período", r.methodology.period || "—"],
             ["Recorte", r.methodology.geography || "—"], ["Limitações e vieses", r.methodology.limitations || "—"]],
      theme: "grid", styles: { fontSize: 8.5, cellPadding: 5 },
      headStyles: { fillColor: DARK, textColor: 255 }, margin: { left: M, right: M },
    });
    y = doc.lastAutoTable.finalY + 16;
  }

  if (r.key_numbers?.length) {
    autoTable(doc, {
      startY: y, head: [["Indicador", "Valor", "Leitura"]],
      body: r.key_numbers.map((n) => [n.label, n.value, n.reading]),
      theme: "striped", styles: { fontSize: 8.5, cellPadding: 5, valign: "top" },
      headStyles: { fillColor: ORANGE, textColor: 0 },
      columnStyles: { 1: { fontStyle: "bold", cellWidth: 80 } }, margin: { left: M, right: M },
    });
    y = doc.lastAutoTable.finalY + 16;
  }

  const sections = [
    ["O que a pesquisa afirma", (r.stated_findings || []).map((x) => [x])],
    ["Contradições identificadas", (r.contradictions || []).map((x) => [x])],
    ["Perguntas que a pesquisa deveria ter feito", (r.missing_questions || []).map((x) => [x])],
  ];
  for (const [title, body] of sections) {
    if (!body.length) continue;
    autoTable(doc, {
      startY: y, head: [[title]], body, theme: "plain",
      styles: { fontSize: 9, cellPadding: 4 }, headStyles: { fillColor: DARK, textColor: 255 },
      margin: { left: M, right: M },
    });
    y = doc.lastAutoTable.finalY + 14;
  }

  if (r.unstated_insights?.length) {
    doc.addPage(); y = M;
    para("O que a pesquisa NÃO disse — conjecturas da Places", 15, true, DARK);
    r.unstated_insights.forEach((u, i) => {
      para(`${i + 1}. ${u.title}${u.confidence ? `  (${u.confidence}% de confiança)` : ""}`, 11.5, true);
      para(`Raciocínio: ${u.reasoning}`, 9);
      para(`O que isso muda: ${u.implication}`, 9, true, [120, 45, 0]);
    });
  }

  if (r.opportunities?.length || r.risks?.length) {
    autoTable(doc, {
      startY: y + 4,
      head: [["Oportunidades e riscos", "Ação / mitigação"]],
      body: [...(r.opportunities || []).map((o) => [`[OPORTUNIDADE] ${o.title}`, o.action]),
             ...(r.risks || []).map((x) => [`[RISCO] ${x.title}`, x.mitigation])],
      theme: "grid", styles: { fontSize: 8.5, cellPadding: 5, valign: "top" },
      headStyles: { fillColor: ORANGE, textColor: 0 }, margin: { left: M, right: M },
    });
    y = doc.lastAutoTable.finalY + 16;
  }

  para("Recomendação Places para os próximos 30 dias", 12, true, DARK);
  para(r.places_recommendation, 10);

  const pages = doc.getNumberOfPages();
  for (let p = 1; p <= pages; p += 1) {
    doc.setPage(p);
    doc.setFontSize(7.5);
    doc.setTextColor(150, 150, 150);
    doc.text(`Places · Leitura de Pesquisa · página ${p}/${pages}`, M, H - 18);
  }
  doc.save(`places-leitura-pesquisa-${new Date().toISOString().slice(0, 10)}.pdf`);
}
