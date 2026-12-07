import jsPDF from "jspdf";
import autoTable from "jspdf-autotable";
import { fmtFull } from "./format";

const ORANGE = [255, 94, 0];
const DARK = [17, 17, 17];

/** Converte o SVG de um gráfico Recharts em PNG para embutir no PDF. */
async function svgToPng(svg, bg = "#141414") {
  const clone = svg.cloneNode(true);
  const w = svg.clientWidth || 600;
  const h = svg.clientHeight || 260;
  clone.setAttribute("width", w);
  clone.setAttribute("height", h);
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  const xml = new XMLSerializer().serializeToString(clone);
  const url = `data:image/svg+xml;base64,${window.btoa(unescape(encodeURIComponent(xml)))}`;
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = w * 1.6;
      canvas.height = h * 1.6;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      resolve({ data: canvas.toDataURL("image/jpeg", 0.82), ratio: h / w });
    };
    img.onerror = () => resolve(null);
    img.src = url;
  });
}

const SEV_LABEL = {
  oportunidade: "OPORTUNIDADE",
  atencao: "ATENÇÃO",
  critico: "CRÍTICO",
  tendencia: "TENDÊNCIA",
};

/**
 * Relatório executivo em PDF montado a partir do que está na tela:
 * fontes ativas, KPIs, funil, gráficos e os insights + dicas da IA.
 */
export async function buildReportPdf({ clientName, moduleLabel, sources = [], kpis = [], funnel = [], insights = [], headline = "", dataGaps = [], experiments = [] }) {
  const doc = new jsPDF({ unit: "pt", format: "a4" });
  const W = doc.internal.pageSize.getWidth();
  const M = 40;
  let y = 0;

  // Cabeçalho
  doc.setFillColor(...DARK);
  doc.rect(0, 0, W, 96, "F");
  doc.setTextColor(255, 255, 255);
  doc.setFont("helvetica", "bold");
  doc.setFontSize(22);
  doc.text("places.", M, 44);
  doc.setFillColor(...ORANGE);
  doc.circle(M + 74, 38, 3.5, "F");
  doc.setFontSize(10);
  doc.setFont("helvetica", "normal");
  doc.setTextColor(200, 200, 200);
  doc.text("Relatório de Inteligência", M, 64);
  doc.setFontSize(9);
  doc.text(`${moduleLabel} · ${clientName || "Cliente Places"} · ${new Date().toLocaleString("pt-BR")}`, M, 80);
  y = 120;

  if (headline) {
    doc.setTextColor(30, 30, 30);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(13);
    const lines = doc.splitTextToSize(headline, W - M * 2);
    doc.text(lines, M, y);
    y += lines.length * 17 + 10;
  }

  // Fontes de informação
  if (sources.length) {
    autoTable(doc, {
      startY: y,
      head: [["Fontes de informação usadas neste relatório", "Linhas"]],
      body: sources.map((s) => [s.filename, (s.rows || 0).toLocaleString("pt-BR")]),
      theme: "grid",
      styles: { fontSize: 8.5, cellPadding: 5 },
      headStyles: { fillColor: DARK, textColor: 255 },
      columnStyles: { 1: { halign: "right", cellWidth: 70 } },
      margin: { left: M, right: M },
    });
    y = doc.lastAutoTable.finalY + 18;
  }

  // KPIs
  if (kpis.length) {
    autoTable(doc, {
      startY: y,
      head: [["Indicador", "Valor"]],
      body: kpis.map((k) => [k.label, fmtFull(k.value, k.format)]),
      theme: "striped",
      styles: { fontSize: 9, cellPadding: 5 },
      headStyles: { fillColor: ORANGE, textColor: 0 },
      columnStyles: { 1: { halign: "right", fontStyle: "bold" } },
      margin: { left: M, right: M },
    });
    y = doc.lastAutoTable.finalY + 18;
  }

  // Funil
  if (funnel.length) {
    autoTable(doc, {
      startY: y,
      head: [["Etapa do funil", "Volume", "% da base"]],
      body: funnel.map((f) => [f.stage, (f.value || 0).toLocaleString("pt-BR"), `${f.rate}%`]),
      theme: "grid",
      styles: { fontSize: 9, cellPadding: 5 },
      headStyles: { fillColor: DARK, textColor: 255 },
      columnStyles: { 1: { halign: "right" }, 2: { halign: "right" } },
      margin: { left: M, right: M },
    });
    y = doc.lastAutoTable.finalY + 18;
  }

  // Gráficos da tela
  const containers = Array.from(document.querySelectorAll("[data-chart-export]"));
  for (const c of containers.slice(0, 8)) {
    const svg = c.querySelector("svg");
    if (!svg) continue;
    const png = await svgToPng(svg);
    if (!png) continue;
    const imgW = W - M * 2;
    const imgH = Math.min(220, imgW * png.ratio);
    if (y + imgH + 40 > doc.internal.pageSize.getHeight() - M) {
      doc.addPage();
      y = M;
    }
    const title = c.querySelector("h3")?.textContent || "";
    doc.setTextColor(30, 30, 30);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(10);
    doc.text(title, M, y);
    y += 8;
    doc.addImage(png.data, "JPEG", M, y, imgW, imgH);
    y += imgH + 20;
  }

  // Insights + dicas
  if (insights.length) {
    doc.addPage();
    y = M;
    doc.setTextColor(...DARK);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(15);
    doc.text("Insights e plano de ação", M, y);
    y += 22;

    insights.forEach((ins, i) => {
      const bodyLines = doc.splitTextToSize(ins.body || "", W - M * 2 - 16);
      const tipLines = doc.splitTextToSize(`DICA ACIONÁVEL: ${ins.tip || ""}`, W - M * 2 - 24);
      const blockH = 46 + bodyLines.length * 12 + tipLines.length * 12 + 18;
      if (y + blockH > doc.internal.pageSize.getHeight() - M) {
        doc.addPage();
        y = M;
      }
      doc.setDrawColor(225, 225, 225);
      doc.setFillColor(250, 250, 250);
      doc.roundedRect(M, y, W - M * 2, blockH, 6, 6, "FD");

      doc.setFontSize(7.5);
      doc.setTextColor(...ORANGE);
      doc.setFont("helvetica", "bold");
      doc.text(`${SEV_LABEL[ins.severity] || "INSIGHT"}${ins.confidence ? `  ·  ${ins.confidence}% de confiança` : ""}`, M + 10, y + 16);

      doc.setFontSize(11.5);
      doc.setTextColor(20, 20, 20);
      doc.text(doc.splitTextToSize(`${i + 1}. ${ins.title || ""}`, W - M * 2 - 20), M + 10, y + 32);

      if (ins.metric) {
        doc.setFontSize(8.5);
        doc.setTextColor(90, 90, 90);
        doc.setFont("helvetica", "normal");
        doc.text(ins.metric, M + 10, y + 44);
      }

      doc.setFont("helvetica", "normal");
      doc.setFontSize(9);
      doc.setTextColor(50, 50, 50);
      doc.text(bodyLines, M + 10, y + 58);

      const tipY = y + 58 + bodyLines.length * 12 + 6;
      doc.setFillColor(255, 240, 230);
      doc.rect(M + 10, tipY - 9, W - M * 2 - 20, tipLines.length * 12 + 12, "F");
      doc.setFillColor(...ORANGE);
      doc.rect(M + 10, tipY - 9, 3, tipLines.length * 12 + 12, "F");
      doc.setTextColor(120, 45, 0);
      doc.setFont("helvetica", "bold");
      doc.setFontSize(8.5);
      doc.text(tipLines, M + 20, tipY);

      y += blockH + 12;
    });
  }

  if (experiments.length) {
    if (y + 80 > doc.internal.pageSize.getHeight() - M) { doc.addPage(); y = M; }
    autoTable(doc, {
      startY: y,
      head: [["Próximos testes de marketing", "Hipótese", "Como rodar"]],
      body: experiments.map((x) => [x.title || "", x.hypothesis || "", x.how || ""]),
      theme: "grid",
      styles: { fontSize: 8.5, cellPadding: 5, valign: "top" },
      headStyles: { fillColor: ORANGE, textColor: 0 },
      columnStyles: { 0: { cellWidth: 120, fontStyle: "bold" } },
      margin: { left: M, right: M },
    });
    y = doc.lastAutoTable.finalY + 18;
  }

  if (dataGaps.length) {
    if (y + 60 > doc.internal.pageSize.getHeight() - M) { doc.addPage(); y = M; }
    autoTable(doc, {
      startY: y,
      head: [["O que falta nas planilhas para elevar a precisão"]],
      body: dataGaps.map((g) => [g]),
      theme: "plain",
      styles: { fontSize: 9, cellPadding: 4 },
      headStyles: { fillColor: DARK, textColor: 255 },
      margin: { left: M, right: M },
    });
  }

  const pages = doc.getNumberOfPages();
  for (let p = 1; p <= pages; p += 1) {
    doc.setPage(p);
    doc.setFontSize(7.5);
    doc.setTextColor(150, 150, 150);
    doc.text(`Places · Inteligência imobiliária · página ${p}/${pages}`, M, doc.internal.pageSize.getHeight() - 18);
  }

  const slug = (moduleLabel || "relatorio").toLowerCase().replace(/[^a-z]+/g, "-");
  doc.save(`places-inteligencia-${slug}-${new Date().toISOString().slice(0, 10)}.pdf`);
}
