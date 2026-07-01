import React, { useState, useMemo } from "react";
import { useParams, Link, Navigate } from "react-router-dom";
import { useContent } from "@/lib/content";
import { useLang } from "@/lib/lang";
import Reveal from "@/components/places/Reveal";
import CaseAudioPlayer from "@/components/places/CaseAudioPlayer";
import SEO from "@/components/places/SEO";
import VideoEmbed from "@/components/places/VideoEmbed";
import { Sparkles, ChevronRight, Loader2 } from "lucide-react";
import axios from "axios";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

// Multi-language block labels for the case narrative sections
const BLOCK_LABELS = {
  pt: { situation: "Situação", solution: "Solução", strategy: "Estratégia", deliveries: "Entregas", results: "Resultados" },
  en: { situation: "Situation", solution: "Solution", strategy: "Strategy", deliveries: "Deliveries", results: "Results" },
  es: { situation: "Situación", solution: "Solución", strategy: "Estrategia", deliveries: "Entregas", results: "Resultados" },
};

const FICHA = {
  pt: { title: "Ficha técnica", empr: "Empreendimento", inc: "Incorporadora", direction: "Direção", type: "Tipo", cat: "Categorias", loc: "Localização", typologies: "Tipologias", sizes: "Metragens", period: "Período", services: "Serviços", summarize: "Resumir este case em 5 pontos", quero: "Quero um projeto assim.", client: "Quero ser cliente", seeAll: "Veja todos os cases" },
  en: { title: "Fact sheet", empr: "Project", inc: "Developer", direction: "Direction", type: "Type", cat: "Categories", loc: "Location", typologies: "Typologies", sizes: "Sizes", period: "Period", services: "Services", summarize: "Summarize this case in 5 points", quero: "I want a project like this.", client: "Become a client", seeAll: "See all cases" },
  es: { title: "Ficha técnica", empr: "Proyecto", inc: "Desarrolladora", direction: "Dirección", type: "Tipo", cat: "Categorías", loc: "Ubicación", typologies: "Tipologías", sizes: "Metrajes", period: "Período", services: "Servicios", summarize: "Resumir este caso en 5 puntos", quero: "Quiero un proyecto así.", client: "Quiero ser cliente", seeAll: "Ver todos los casos" },
};

export default function CaseDetail() {
  const { slug } = useParams();
  const { cases: CASES } = useContent();
  const { lang } = useLang();
  const L = FICHA[lang] || FICHA.pt;
  const BL = BLOCK_LABELS[lang] || BLOCK_LABELS.pt;
  const c = CASES.find((x) => x.slug === slug);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(false);

  const blocks = useMemo(() => c ? [
    { t: BL.situation, v: c.situation },
    { t: BL.solution, v: c.solution },
    { t: BL.strategy, v: c.strategy },
    { t: BL.deliveries, v: c.deliveries },
    c.results && { t: BL.results, v: c.results },
  ].filter(Boolean) : [], [c, BL]);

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
      <SEO
        title={c.meta_title || `${c.title} — ${c.developer}`}
        description={c.meta_description || c.concept || `${c.title}: case ${c.developer} em ${c.city}/${c.state}. ${(c.results || c.deliveries || "").slice(0, 140)}`}
        image={c.og_image || c.cover}
        type="article"
        focusKeyword={c.main_keyword || c.type}
        keywords={c.secondary_keywords || [c.developer, c.city, ...(c.categories || [])].filter(Boolean)}
        noindex={!!c.noindex}
        article={{
          published: c.published_at || `${c.year}-01-01`,
          modified: c.updated_at || c.published_at,
          author: c.director || "Places",
          section: c.type,
          tags: [c.main_keyword, ...(c.secondary_keywords || []), ...(c.categories || [])].filter(Boolean),
        }}
        breadcrumbs={[
          { name: "Home", url: typeof window !== "undefined" ? window.location.origin + "/" : "/" },
          { name: "Cases", url: typeof window !== "undefined" ? window.location.origin + "/cases" : "/cases" },
          { name: c.title, url: typeof window !== "undefined" ? window.location.href : `/cases/${c.slug}` },
        ]}
      />
      <section className="theme-light pt-32 pb-8">
        <div className="max-w-[1440px] mx-auto px-6 md:px-12">
          <div className="flex items-center gap-2 text-xs text-neutral-500 mb-6" data-testid="breadcrumb"><Link to="/" className="hover:text-black">Home</Link><ChevronRight className="w-3 h-3" /><Link to="/cases" className="hover:text-black">Cases</Link><ChevronRight className="w-3 h-3" /><span className="text-black">{c.title}</span></div>
          <Reveal><h1 className="font-display text-5xl md:text-7xl lg:text-8xl leading-[0.95] max-w-5xl">{c.concept}</h1><p className="mt-6 text-xs uppercase tracking-widest text-neutral-500">{c.developer} · {c.city}/{c.state} · {c.year}</p></Reveal>
        </div>
      </section>

      <section className="theme-light">
        <div className="max-w-[1440px] mx-auto px-6 md:px-12">
          <Reveal>
            {c.video_url ? (
              <div className="mb-8"><VideoEmbed src={c.video_url} poster={c.cover} title={c.title} aspect="aspect-[16/9]" /></div>
            ) : (
              <div className="aspect-[16/9] overflow-hidden mb-8"><img src={c.cover} alt={c.title} className="w-full h-full object-cover" /></div>
            )}
          </Reveal>
        </div>
      </section>

      <section className="theme-light py-16">
        <div className="max-w-[1440px] mx-auto px-6 md:px-12 grid md:grid-cols-12 gap-12">
          <aside className="md:col-span-4 md:sticky md:top-32 md:self-start space-y-4">
            <div className="border border-black/10 p-6" data-testid="case-ficha">
              <div className="text-xs uppercase tracking-widest text-neutral-500 mb-4">{L.title}</div>
              <dl className="space-y-3 text-sm">
                <div><dt className="text-neutral-500 text-xs">{L.empr}</dt><dd className="font-semibold">{c.title}</dd></div>
                <div><dt className="text-neutral-500 text-xs">{L.inc}</dt><dd>{c.developer}</dd></div>
                {c.director && <div data-testid="case-director"><dt className="text-neutral-500 text-xs">{L.direction}</dt><dd>{c.director}</dd></div>}
                <div><dt className="text-neutral-500 text-xs">{L.type}</dt><dd>{c.type}</dd></div>
                <div><dt className="text-neutral-500 text-xs">{L.cat}</dt><dd>{(c.categories || []).join(", ")}</dd></div>
                <div><dt className="text-neutral-500 text-xs">{L.loc}</dt><dd>{c.city}/{c.state}</dd></div>
                <div><dt className="text-neutral-500 text-xs">{L.typologies}</dt><dd>{c.typologies}</dd></div>
                <div><dt className="text-neutral-500 text-xs">{L.sizes}</dt><dd>{c.sizes || "—"}</dd></div>
                <div><dt className="text-neutral-500 text-xs">{L.period}</dt><dd>{c.period}</dd></div>
                <div><dt className="text-neutral-500 text-xs">{L.services}</dt><dd className="flex flex-wrap gap-1 mt-1">{(c.services || []).map((s) => <span key={s} className="text-[10px] bg-black text-white px-2 py-0.5">{s}</span>)}</dd></div>
              </dl>
              <button onClick={generateSummary} disabled={loading} data-testid="ai-summary-btn" className="mt-6 w-full btn-sharp bg-black text-white rounded-full justify-center text-xs hover:bg-accent-yellow hover:text-black transition-colors">{loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <><Sparkles className="w-4 h-4 text-accent-yellow" /> {L.summarize}</>}</button>
              {summary && (<ul className="mt-4 space-y-2" data-testid="ai-summary-result">{summary.map((p, i) => (<li key={`pt-${i}-${p.slice(0,10)}`} className="text-xs border-l-2 border-accent-yellow pl-3">{p}</li>))}</ul>)}
            </div>
            {/* Audio player fica horizontalmente alinhado com a ficha/summary — bloco lateral */}
            <CaseAudioPlayer slug={c.slug} defaultLang={lang} />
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
        <Reveal><div className="font-display text-4xl md:text-6xl mb-8">{L.quero}</div><div className="flex flex-wrap justify-center gap-3"><Link to="/contato?intent=client" className="bg-accent-yellow text-black btn-sharp rounded-full hover:bg-white transition-colors" data-testid="case-cta-client">{L.client}</Link><Link to="/cases" className="border border-white/30 btn-sharp rounded-full hover:bg-white hover:text-black transition-colors">{L.seeAll}</Link></div></Reveal>
      </div></section>
    </>
  );
}
