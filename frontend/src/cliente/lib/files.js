import { clientApi } from "./api";

/** Abre um arquivo protegido (PDF, JPG) numa aba nova, sem expor o storage. */
export async function openInline(path) {
  const res = await clientApi.get(path, { responseType: "blob" });
  const url = URL.createObjectURL(res.data);
  window.open(url, "_blank", "noopener");
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}

export async function downloadFile(path, filename) {
  const res = await clientApi.get(path, { responseType: "blob" });
  const url = URL.createObjectURL(res.data);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename || "arquivo";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}

/** URL autenticada por cookie — serve para <img> de aprovação em JPG. */
export function inlineUrl(path) {
  return `${process.env.REACT_APP_BACKEND_URL}/api/client${path}`;
}
