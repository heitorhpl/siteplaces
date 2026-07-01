import React, { useState, useMemo } from "react";
import { useParams, Link, Navigate } from "react-router-dom";
import { useContent } from "@/lib/content";
import Reveal from "@/components/places/Reveal";
import CaseAudioPlayer from "@/components/places/CaseAudioPlayer";
import { Sparkles, ChevronRight, Loader2 } from "lucide-react";
import axios from "axios";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function CaseDetail() {
  const { slug } = useParams();
  const { cases: CASES } = useContent();
  const c = CASES.find((x) => x.slug === slug);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(false);

  const blocks = useMemo(() => c ? [
    { t: "Situação", v: c.situation },
    { t: "Solução", v: c.solution },
    { t: "Estratégia", v: c.strategy },
    { t: "Entregas", v: c.deliveries },
    c.results && { t: "Resultados", v: c.results },
  ].filter(Boolean) : [], [c]);

  if (!c) return <Navigate to="/cases" replace />;

  const generateSummary = async () => {
    setLoading(true);
    try {
      const { data } = await axios.post(`${API}/ai/summarize-case`, {
        title: c.title, situation: c.situation, solution: c.solution, strategy: c.strategy, deliveries: c.deliveries, results: c.results || "",
      });
      setSummary(data.points || []);
    } finally { setLoading(false); }
  };

  return (
    <>
      <section className="theme-light pt-32 pb-8">
        <div className="max-w-[1440px] mx-auto px-6 md:px-12">
          <div className="flex items-center gap-2 text-xs text-neutral-500 mb-6" data-testid="breadcrumb"><Link to="/" className="hover:text-black">Home</Link><ChevronRight className="w-3 h-3" /><Link to="/cases" className="hover:text-black">Cases</Link><ChevronRight className="w-3 h-3" /><span className="text-black">{c.title}</span></div>
          <Reveal><h1 className="font-display text-5xl md:text-7xl lg:text-8xl leading-[0.95] max-w-5xl">{c.concept}</h1><p className="mt-6 text-xs uppercase tracking-widest text-neutral-500">{c.developer} · {c.city}/{c.state} · {c.year}</p></Reveal>
        </div>
      </section>

      <section className="theme-light">
        <div className="max-w-[1440px] mx-auto px-6 md:px-12">
          <Reveal><div className="aspect-[16/9] overflow-hidden mb-8"><img src={c.cover} alt={c.title} className="w-full h-full object-cover" /></div></Reveal>
          <Reveal delay={0.1}>
            <div className="max-w-2xl mx-auto -mt-4 mb-4"><CaseAudioPlayer slug={c.slug} /></div>
          </Reveal>
        </div>
      </section>

      <section className="theme-light py-16">
        <div className="max-w-[1440px] mx-auto px-6 md:px-12 grid md:grid-cols-12 gap-12">
          <aside className="md:col-span-4 md:sticky md:top-32 md:self-start">
            <div className="border border-black/10 p-6"><div className="text-xs uppercase tracking-widest text-neutral-500 mb-4">Ficha técnica</div>
              <dl className="space-y-3 text-sm">
                <div><dt className="text-neutral-500 text-xs">Empreendimento</dt><dd className="font-semibold">{c.title}</dd></div>
                <div><dt className="text-neutral-500 text-xs">Incorporadora</dt><dd>{c.developer}</dd></div>
                <div><dt className="text-neutral-500 text-xs">Tipo</dt><dd>{c.type}</dd></div>
                <div><dt className="text-neutral-500 text-xs">Categorias</dt><dd>{(c.categories || []).join(", ")}</dd></div>
                <div><dt className="text-neutral-500 text-xs">Localização</dt><dd>{c.city}/{c.state}</dd></div>
                <div><dt className="text-neutral-500 text-xs">Tipologias</dt><dd>{c.typologies}</dd></div>
                <div><dt className="text-neutral-500 text-xs">Metragens</dt><dd>{c.sizes || "—"}</dd></div>
                <div><dt className="text-neutral-500 text-xs">Período</dt><dd>{c.period}</dd></div>
                <div><dt className="text-neutral-500 text-xs">Serviços</dt><dd className="flex flex-wrap gap-1 mt-1">{(c.services || []).map((s) => <span key={s} className="text-[10px] bg-black text-white px-2 py-0.5">{s}</span>)}</dd></div>
              </dl>
              <button onClick={generateSummary} disabled={loading} data-testid="ai-summary-btn" className="mt-6 w-full btn-sharp bg-black text-white rounded-full justify-center text-xs">{loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <><Sparkles className="w-4 h-4 text-accent-yellow" /> Resumir este case em 5 pontos</>}</button>
              {summary && (<ul className="mt-4 space-y-2" data-testid="ai-summary-result">{summary.map((p, i) => (<li key={`pt-${i}-${p.slice(0,10)}`} className="text-xs border-l-2 border-accent-yellow pl-3">{p}</li>))}</ul>)}
            </div>
          </aside>

          <div className="md:col-span-8 space-y-12">
            {blocks.map((b) => (
              <Reveal key={b.t}><div className="grid md:grid-cols-12 gap-6"><div className="md:col-span-3 text-xs uppercase tracking-widest text-accent-orange">{b.t}</div><div className="md:col-span-9 text-lg leading-relaxed text-neutral-800">{b.v}</div></div></Reveal>
            ))}
          </div>
        </div>
      </section>

      {c.gallery?.length > 0 && (
        <section className="theme-light py-16 space-y-8">
          {(c.gallery || []).map((g, i) => (<Reveal key={`gallery-${c.slug}-${i}`}><div className="max-w-[1440px] mx-auto px-6 md:px-12"><div className="aspect-[16/9] overflow-hidden"><img src={g} alt="" loading="lazy" className="w-full h-full object-cover" /></div></div></Reveal>))}
        </section>
      )}

      <section className="theme-dark py-24 text-center"><div className="max-w-[1440px] mx-auto px-6 md:px-12">
        <Reveal><div className="font-display text-4xl md:text-6xl mb-8">Quero um projeto assim.</div><div className="flex flex-wrap justify-center gap-3"><Link to="/contato?intent=client" className="bg-accent-yellow text-black btn-sharp rounded-full" data-testid="case-cta-client">Quero ser cliente</Link><Link to="/cases" className="border border-white/30 btn-sharp rounded-full">Veja todos os cases</Link></div></Reveal>
      </div></section>
    </>
  );
}
