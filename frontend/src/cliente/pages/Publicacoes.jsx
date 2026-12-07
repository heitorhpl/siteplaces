import React, { useCallback, useEffect, useState } from "react";
import { motion } from "framer-motion";
import { toast } from "sonner";
import { BookOpen, Download, Loader2, Sparkles, FileText } from "lucide-react";
import { clientApi } from "../lib/api";

const CATEGORY_LABEL = {
  tendencias: "Tendências",
  mercado: "Panorama de mercado",
  pesquisa: "Pesquisa",
  cases: "Cases e benchmarks",
  guia: "Guia prático",
};

/** Publicações Exclusivas — material produzido pela Places para os clientes. */
export default function Publicacoes() {
  const [pubs, setPubs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await clientApi.get("/publications");
      setPubs(data || []);
    } catch {
      setPubs([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const download = async (p) => {
    setBusy(p.id);
    try {
      const res = await clientApi.get(`/publications/${p.id}/download`, { responseType: "blob" });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url; a.download = p.filename; a.click();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
      setPubs((list) => list.map((x) => (x.id === p.id ? { ...x, read: true } : x)));
      window.dispatchEvent(new Event("places:publications-read"));
    } catch {
      toast.error("Não consegui baixar esta publicação.");
    }
    setBusy("");
  };

  const unread = pubs.filter((p) => !p.read).length;

  return (
    <div className="space-y-6" data-testid="cliente-publicacoes">
      <header>
        <div className="text-[10px] uppercase tracking-widest font-semibold text-accent-orange flex items-center gap-1.5">
          <BookOpen className="w-3 h-3" /> Publicações exclusivas
        </div>
        <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight text-white">
          Material que só os clientes Places recebem
        </h1>
        <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl leading-relaxed">
          Estudos, panoramas de mercado e leituras de tendência produzidos pela agência. Toda publicação nova aparece
          aqui com aviso no menu até você abrir.
        </p>
      </header>

      {unread > 0 && (
        <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }}
          data-testid="publicacoes-unread-banner"
          className="border border-accent-orange/40 bg-accent-orange/[0.08] rounded-2xl p-4 flex items-center gap-3">
          <Sparkles className="w-5 h-5 text-accent-orange shrink-0" />
          <div className="text-xs text-neutral-200">
            <strong className="text-white">{unread} publicação(ões) nova(s)</strong> esperando por você desde o último acesso.
          </div>
        </motion.div>
      )}

      {loading && <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">{[0, 1, 2].map((i) => <div key={i} className="h-44 rounded-2xl bg-white/[0.04] animate-pulse" />)}</div>}

      {!loading && !pubs.length && (
        <div className="border border-dashed border-white/15 rounded-2xl p-10 text-center" data-testid="publicacoes-empty">
          <BookOpen className="w-7 h-7 text-neutral-600 mx-auto mb-3" />
          <div className="font-display text-lg text-white">Nenhuma publicação disponível ainda</div>
          <p className="text-xs text-neutral-400 mt-1.5 max-w-lg mx-auto">
            Assim que a Places publicar um estudo ou panorama para você, ele aparece aqui — e o menu avisa.
          </p>
        </div>
      )}

      {!loading && pubs.length > 0 && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {pubs.map((p, i) => (
            <motion.article key={p.id} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}
              data-testid={`publicacao-${p.id}`}
              className={`border rounded-2xl p-5 flex flex-col gap-2 transition-all ${p.read ? "border-white/10 bg-[#121212]" : "border-accent-orange/45 bg-accent-orange/[0.06]"}`}>
              <div className="flex items-center justify-between gap-2">
                <span className="text-[10px] uppercase tracking-widest font-bold text-accent-orange">
                  {CATEGORY_LABEL[p.category] || p.category}
                </span>
                {!p.read && <span data-testid={`publicacao-novo-${p.id}`} className="text-[9px] font-bold uppercase tracking-widest bg-accent-orange text-black px-2 py-0.5 rounded-full">novo</span>}
              </div>
              <h3 className="font-display text-base text-white leading-snug">{p.title}</h3>
              {p.summary && <p className="text-xs text-neutral-400 leading-relaxed flex-1">{p.summary}</p>}
              <div className="text-[10px] font-mono text-neutral-600 flex items-center gap-1.5">
                <FileText className="w-3 h-3" /> {Math.round((p.size || 0) / 1024).toLocaleString("pt-BR")} KB ·{" "}
                {new Date(p.created_at).toLocaleDateString("pt-BR")}
              </div>
              <button onClick={() => download(p)} data-testid={`publicacao-download-${p.id}`}
                className="mt-1 text-[11px] font-bold bg-gradient-to-r from-accent-orange to-accent-yellow text-black px-4 py-2.5 rounded-full flex items-center justify-center gap-1.5">
                {busy === p.id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />} Baixar PDF
              </button>
            </motion.article>
          ))}
        </div>
      )}
    </div>
  );
}
