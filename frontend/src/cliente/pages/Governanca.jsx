import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { toast } from "sonner";
import {
  Presentation, Handshake, Route, Sprout, FileText, Play, X, ArrowUpRight, Loader2,
} from "lucide-react";
import { clientApi } from "../lib/api";
import { openInline } from "../lib/files";

const ICONS = { presentation: Presentation, handshake: Handshake, route: Route, sprout: Sprout };

/** Governança: vitrine de blocos — PDF ou vídeo do YouTube — na ordem definida pela Places. */
export default function Governanca() {
  const { section } = useParams();
  const [data, setData] = useState(null);
  const [video, setVideo] = useState(null);
  const [opening, setOpening] = useState("");

  const load = useCallback(() => {
    setData(null);
    clientApi.get(`/governance/${section}`).then(({ data }) => setData(data)).catch(() => setData({ items: [] }));
  }, [section]);

  useEffect(() => { load(); }, [load]);

  const open = async (item) => {
    if (item.kind === "video") return setVideo(item);
    setOpening(item.id);
    try {
      await openInline(`/governance/item/${item.id}/file`);
    } catch {
      toast.error("Não consegui abrir este documento.");
    }
    setOpening("");
  };

  const meta = data?.section;
  const Icon = ICONS[meta?.icon] || FileText;

  return (
    <div className="space-y-7" data-testid={`governanca-${section}`}>
      <header className="relative overflow-hidden rounded-3xl border border-white/10 bg-[#101010] px-6 py-7 sm:px-9 sm:py-9">
        <div className="absolute -right-16 -top-16 w-64 h-64 rounded-full bg-accent-orange/10 blur-3xl" />
        <div className="absolute inset-0 opacity-[0.07]"
          style={{ backgroundImage: "repeating-linear-gradient(135deg, #fff 0 1px, transparent 1px 11px)" }} />
        <div className="relative">
          <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-accent-orange flex items-center gap-1.5">
            <Icon className="w-3 h-3" /> Governança
          </div>
          <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight mt-1">{meta?.label || "Governança"}</h1>
          <p className="text-xs sm:text-sm text-neutral-400 mt-2 max-w-2xl">{meta?.intro}</p>
        </div>
      </header>

      {!data && <div className="grid sm:grid-cols-2 gap-4">{[0, 1, 2, 3].map((i) => <div key={i} className="h-32 rounded-2xl bg-white/[0.04] animate-pulse" />)}</div>}

      {data && (
        <div className="grid sm:grid-cols-2 gap-4" data-testid="governanca-itens">
          {data.items.map((item, i) => (
            <motion.button
              key={item.id} onClick={() => open(item)}
              initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}
              data-testid={`governanca-item-${item.id}`}
              className="group relative text-left rounded-2xl border border-white/10 bg-[#131313] overflow-hidden hover:border-accent-orange/60 transition-colors"
            >
              <span className={`absolute left-0 top-0 bottom-0 w-1 ${item.kind === "video" ? "bg-accent-yellow" : "bg-accent-orange"} opacity-70 group-hover:opacity-100 transition-opacity`} />
              <div className="p-5 pl-6 flex gap-4 items-start">
                <div className={`w-11 h-11 rounded-xl grid place-items-center shrink-0 border ${
                  item.kind === "video" ? "bg-accent-yellow/10 border-accent-yellow/30 text-accent-yellow" : "bg-accent-orange/10 border-accent-orange/30 text-accent-orange"
                }`}>
                  {opening === item.id ? <Loader2 className="w-5 h-5 animate-spin" /> : item.kind === "video" ? <Play className="w-5 h-5" /> : <FileText className="w-5 h-5" />}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="text-[9px] uppercase tracking-[0.18em] font-bold text-neutral-500">
                      {item.kind === "video" ? "Vídeo" : "Documento"}{item.tag ? ` · ${item.tag}` : ""}
                    </span>
                  </div>
                  <h3 className="font-display text-lg leading-tight text-white mt-0.5">{item.title}</h3>
                  {item.summary && <p className="text-xs text-neutral-400 mt-1.5 line-clamp-3">{item.summary}</p>}
                </div>
                <ArrowUpRight className="w-4 h-4 text-neutral-600 group-hover:text-accent-orange group-hover:-translate-y-0.5 group-hover:translate-x-0.5 transition-all shrink-0" />
              </div>
              {item.kind === "video" && item.video_id && (
                <div className="h-28 bg-black/60 overflow-hidden">
                  <img src={`https://img.youtube.com/vi/${item.video_id}/mqdefault.jpg`} alt=""
                    className="w-full h-full object-cover opacity-60 group-hover:opacity-90 group-hover:scale-105 transition-all duration-500" />
                </div>
              )}
            </motion.button>
          ))}
          {!data.items.length && (
            <div className="sm:col-span-2 border border-dashed border-white/15 rounded-2xl p-10 text-center" data-testid="governanca-vazio">
              <Icon className="w-7 h-7 text-neutral-600 mx-auto mb-3" />
              <div className="font-display text-lg">Nada publicado nesta seção ainda</div>
              <p className="text-xs text-neutral-400 mt-1.5">Assim que a Places publicar, os documentos e vídeos aparecem aqui.</p>
            </div>
          )}
        </div>
      )}

      <AnimatePresence>
        {video && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            className="fixed inset-0 z-[95] bg-black/90 backdrop-blur-sm flex items-center justify-center p-4"
            onClick={() => setVideo(null)} data-testid="governanca-video-modal">
            <motion.div initial={{ scale: 0.96, y: 20 }} animate={{ scale: 1, y: 0 }} onClick={(e) => e.stopPropagation()}
              className="w-full max-w-4xl">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-display text-xl text-white">{video.title}</h3>
                <button onClick={() => setVideo(null)} data-testid="governanca-video-fechar"
                  className="p-2 text-neutral-400 hover:text-white"><X className="w-5 h-5" /></button>
              </div>
              <div className="aspect-video rounded-xl overflow-hidden border border-white/10 bg-black">
                <iframe title={video.title} className="w-full h-full"
                  src={`https://www.youtube.com/embed/${video.video_id}?autoplay=1&rel=0`}
                  allow="accelerometer; autoplay; clipboard-write; encrypted-media; picture-in-picture"
                  allowFullScreen />
              </div>
              {video.summary && <p className="text-xs text-neutral-400 mt-3">{video.summary}</p>}
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
