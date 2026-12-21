import axios from "axios";
import { api } from "./api";

/**
 * Envia um arquivo de mídia do painel.
 *
 * Quando o servidor usa um bucket (S3/R2), o arquivo vai direto do navegador
 * para o bucket por uma URL assinada — a Vercel não aceita mais de 4,5 MB por
 * requisição. Se o servidor responder {direct: false}, usa o envio de sempre.
 */
export async function uploadMedia(file) {
  let plan = null;
  try {
    const { data } = await api.post("/admin/upload-url", {
      filename: file.name,
      content_type: file.type || "application/octet-stream",
      size: file.size,
    });
    plan = data;
  } catch (e) {
    if (e?.response?.status === 413) throw e;
    plan = null; // servidor antigo sem a rota: segue pelo envio clássico
  }
  if (plan?.direct) {
    await axios.put(plan.upload.url, file, { headers: plan.upload.headers, withCredentials: false });
    const { data } = await api.post(`/admin/upload-complete/${plan.id}`);
    return data;
  }
  const fd = new FormData();
  fd.append("file", file);
  const { data } = await api.post("/admin/upload", fd, { headers: { "Content-Type": "multipart/form-data" } });
  return data;
}
