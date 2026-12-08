import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { Radar as RadarIcon, ArrowUpRight, MapPin, Building2, ExternalLink } from "lucide-react";
import { clientApi } from "../lib/api";

const KIND_TONE = {
  publicacao: "text-accent-orange border-accent-orange/40",
  pesquisa: "text-sky-300 border-sky-400/40",
  tendencia: "text-fuchsia-300 border-fuchsia-400/40",
  talkie: "text-emerald-300 border-emerald-400/40",
  insight: "text-accent-yellow border-accent-yellow/40",
  mercado: "text-neutral-300 border-white/20",
};

const when = (iso) => {
  if (!iso) return "";
  const d = new Date(iso);
  return isNaN(d) ? "" : d.toLocaleDateString("pt-BR", { day: "2-digit", month: "short", year: "numeric" });
};

/** Radar: tudo que chegou de mercado e pesquisa, no contexto dos produtos da conta. */
export default function Radar() {
  const [data, setData] = useState(null);
  const [kind, setKind] = useState("");

  useEffect(() => { clientApi.get("/radar", { params: { days: 180 } }).then(({ data }) => setData(data)).catch(() => setData({ items: [] })); }, []);

  const items = (data?.items || []).filter((i) => !kind || i.kind === kind);

  return (
    <div className="space-y-6" data-testid="cliente-radar">
      <header>
        <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-accent-orange flex items-center gap-1.5">
          <RadarIcon className="w-3 h-3" /> Inteligência de mercado
        </div>
        <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight">Radar</h1>
        <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl">
          Publicações, pesquisas, tendências e leituras liberadas para a sua conta, em ordem de chegada e com o caminho
          para aprofundar cada uma. Fontes externas continuam nas páginas próprias, respeitando licença e acesso.
        </p>
      </header>

      {data?.products?.length > 0 && (
        <section className="rounded-2xl border border-white/10 bg-[#101010] p-4" data-testid="radar-contexto">
          <div className="text-[10px] uppercase tracking-[0.18em] text-neutral-500 mb-2">Seu contexto de leitura</div>
          <div className="flex flex-wrap gap-2">
            {data.products.map((p, i) => (
              <span key={i} className="text-[11px] border border-white/12 rounded-full px-3 py-1.5 text-neutral-300 flex items-center gap-1.5">
                <Building2 className="w-3 h-3 text-accent-yellow" /> {p.name}
                {p.city && <span className="text-neutral-600 flex items-center gap-1"><MapPin className="w-2.5 h-2.5" />{p.city}</span>}
              </span>
            ))}
          </div>
        </section>
      )}

      <div className="flex flex-wrap gap-1.5" data-testid="radar-filtros">
        <button onClick={() => setKind("")} data-testid="radar-filtro-todos"
          className={`text-[10px] uppercase tracking-widest px-3 py-1.5 rounded-full border transition-colors ${!kind ? "bg-accent-orange text-black border-accent-orange font-bold" : "border-white/12 text-neutral-400"}`}>
          tudo
        </button>
        {Object.entries(data?.sources || {}).map(([k, v]) => (
          <button key={k} onClick={() => setKind(k)} data-testid={`radar-filtro-${k}`}
            className={`text-[10px] uppercase tracking-widest px-3 py-1.5 rounded-full border transition-colors ${kind === k ? "bg-accent-orange text-black border-accent-orange font-bold" : "border-white/12 text-neutral-400 hover:border-white/30"}`}>
            {v.label}
          </button>
        ))}
      </div>

      {!data && <div className="space-y-3">{[0, 1, 2].map((i) => <div key={i} className="h-20 rounded-2xl bg-white/[0.04] animate-pulse" />)}</div>}

      <div className="relative pl-4 sm:pl-6" data-testid="radar-timeline">
        <div className="absolute left-0 sm:left-1.5 top-2 bottom-2 w-px bg-gradient-to-b from-accent-orange/60 via-white/10 to-transparent" />
        {items.map((it, i) => (
          <motion.article key={i} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.03 }}
            data-testid={`radar-item-${i}`} className="relative mb-3 ml-3 sm:ml-5 rounded-2xl border border-white/10 bg-[#121212] p-4 hover:border-white/25 transition-colors">
            <span className="absolute -left-[22px] sm:-left-[26px] top-6 w-2 h-2 rounded-full bg-accent-orange" />
            <div className="flex flex-wrap items-center gap-2">
              <span className={`text-[9px] uppercase tracking-widest px-2.5 py-1 rounded-full border bg-black/40 ${KIND_TONE[it.kind] || KIND_TONE.mercado}`}>
                {it.source_label}
              </span>
              {it.context && <span className="text-[10px] text-neutral-500">{it.context}</span>}
              <span className="text-[10px] text-neutral-600 ml-auto">{when(it.at)}</span>
            </div>
            <h2 className="text-sm sm:text-base text-white mt-2 leading-snug">{it.title}</h2>
            {it.summary && <p className="text-[11px] text-neutral-500 mt-1 leading-relaxed">{it.summary}</p>}
            <Link to={it.link} className="text-[10px] uppercase tracking-widest text-accent-orange mt-2 inline-flex items-center gap-1">
              aprofundar <ArrowUpRight className="w-3 h-3" />
            </Link>
          </motion.article>
        ))}
        {data && !items.length && (
          <div className="ml-3 sm:ml-5 text-xs text-neutral-500" data-testid="radar-vazio">
            Nenhum material novo nesta categoria ainda.
          </div>
        )}
      </div>

      <section className="grid sm:grid-cols-3 gap-2.5" data-testid="radar-externas">
        {(data?.external || []).map((e) => (
          <Link key={e.id} to={e.link} data-testid={`radar-externa-${e.id}`}
            className="border border-white/10 rounded-xl px-4 py-3 hover:border-accent-orange/50 transition-colors">
            <div className="text-sm text-white flex items-center gap-1.5">{e.label} <ExternalLink className="w-3 h-3 text-neutral-600" /></div>
            <div className="text-[10px] text-neutral-500 mt-0.5">{e.note}</div>
          </Link>
        ))}
      </section>
    </div>
  );
}
