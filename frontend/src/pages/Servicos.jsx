import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import Reveal from "@/components/places/Reveal";
import AnimatedBlob from "@/components/places/AnimatedBlob";
import SEO from "@/components/places/SEO";
import { useContent } from "@/lib/content";
import { useLang } from "@/lib/lang";
import { ArrowRight, Sparkles } from "lucide-react";
import axios from "axios";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function Servicos() {
  const { services: SERVICES } = useContent();
  const { t } = useLang();
  const S = t.service || {};
  const [active, setActive] = useState(SERVICES[0]?.slug || "");
  const [recOpen, setRecOpen] = useState(false);
  const [recData, setRecData] = useState({ development_type: "", objective: "", location: "", moment: "lancamento" });
  const [recResult, setRecResult] = useState(null);
  const [recLoading, setRecLoading] = useState(false);
  const navigate = useNavigate();

  const runRec = async () => {
    setRecLoading(true);
    try {
      const { data } = await axios.post(`${API}/ai/recommend-services`, recData);
      setRecResult(data);
    } finally { setRecLoading(false); }
  };

  return (
    <>
      <SEO
        title={t.pages?.servicosTitle || "Serviços"}
        description={t.pages?.servicosSubtitle || "Serviços de ponta a ponta para incorporadoras: branding, narrativa, mídia, performance, CRM e IA."}
        focusKeyword="serviços de marketing imobiliário"
        keywords={["branding imobiliário", "performance imobiliária", "CRM imobiliário", "lançamento imobiliário"]}
        breadcrumbs={[
          { name: "Home", url: typeof window !== "undefined" ? window.location.origin + "/" : "/" },
          { name: "Serviços", url: typeof window !== "undefined" ? window.location.href : "/servicos" },
        ]}
      />
      <section className="theme-light pt-36 pb-16 md:pt-44 grain relative overflow-hidden">
        <AnimatedBlob className="bg-accent-yellow top-0 right-0 w-[500px] h-[500px] opacity-30" />
        <div className="max-w-[1440px] mx-auto px-6 md:px-12 relative">
          <Reveal>
            <div className="text-xs uppercase tracking-widest text-neutral-500 mb-4">{t.pages?.servicosEyebrow || "Serviços"}</div>
            <h1 className="font-display text-5xl md:text-7xl lg:text-8xl leading-[0.95]">{t.pages?.servicosTitle || "Soluções de ponta a ponta para o incorporador."}</h1>
            <p className="mt-6 max-w-2xl text-lg text-neutral-700">{t.pages?.servicosSubtitle || "Uma gama de projetos que cobre desde o desenvolvimento do produto até a sustentação comercial — sempre alinhados ao método Construção de Valor do Lugar."}</p>
            <button onClick={() => { setRecOpen(true); setRecResult(null); }} className="mt-8 btn-sharp bg-black text-white rounded-full inline-flex hover:bg-accent-yellow hover:text-black" data-testid="open-recommender"><Sparkles className="w-4 h-4 text-accent-yellow" /> {t.pages?.servicosRecommender || "Não sabe qual contratar? Pergunte à IA"}</button>
          </Reveal>
        </div>
      </section>

      <section className="theme-light pb-32">
        <div className="max-w-[1440px] mx-auto px-6 md:px-12 grid md:grid-cols-12 gap-10">
          <aside className="hidden md:block md:col-span-3">
            <div className="sticky top-32"><div className="text-xs uppercase tracking-widest text-neutral-500 mb-4">Projetos</div>
              <ul className="space-y-1.5">{SERVICES.map((s) => (<li key={s.slug}><a href={`#${s.slug}`} onClick={() => setActive(s.slug)} className={`block text-sm py-1.5 transition ${active===s.slug?"text-black font-semibold":"text-neutral-500 hover:text-black"}`} data-testid={`sidebar-${s.slug}`}>{s.title}</a></li>))}</ul>
            </div>
          </aside>
          <div className="md:col-span-9 space-y-16">
            {SERVICES.map((s) => (
              <Reveal key={s.slug}>
                <div id={s.slug} className="border-t border-black/10 pt-10 grid md:grid-cols-12 gap-8 scroll-mt-32" onMouseEnter={() => setActive(s.slug)}>
                  <div className="md:col-span-8">
                    <span className="inline-block text-xs px-2 py-1 bg-black text-white mb-3">{s.pillar}</span>
                    <h3 className="font-display text-3xl md:text-4xl mb-3">{s.title}</h3>
                    <p className="text-neutral-700 leading-relaxed">{s.desc}</p>
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4 md:gap-6 mt-6 text-sm">
                      <div><div className="text-xs uppercase tracking-widest text-neutral-500 mb-2">{S.departments || "Departamentos"}</div><div className="flex flex-wrap gap-1.5">{s.departments.map((d) => <span key={d} className="text-[11px] border border-black/10 px-2 py-0.5 rounded-full">{d}</span>)}</div></div>
                      <div><div className="text-xs uppercase tracking-widest text-neutral-500 mb-2">{S.termOptions || "Opções de Prazo"}</div><div className="flex flex-wrap gap-1.5">{s.options.map((o) => <span key={o} className="text-[11px] border border-black/10 px-2 py-0.5 rounded-full">{o}</span>)}</div></div>
                      {Array.isArray(s.remuneration) && s.remuneration.length > 0 && (
                        <div><div className="text-xs uppercase tracking-widest text-neutral-500 mb-2">{S.remunerationOptions || "Opções de Remuneração"}</div><div className="flex flex-wrap gap-1.5">{s.remuneration.map((r) => <span key={r} className="text-[11px] bg-accent-yellow/30 text-black px-2 py-0.5 rounded-full font-medium">{r}</span>)}</div></div>
                      )}
                    </div>
                  </div>
                  <div className="md:col-span-4 flex flex-col gap-4 md:items-end md:text-right"><span className="bg-accent-yellow text-black px-3 py-2 text-xs font-bold tracking-wider self-start md:self-end">{s.benefit.toUpperCase()}</span><Link to={`/contato?intent=client&service=${encodeURIComponent(s.title)}`} className="btn-sharp bg-black text-white rounded-full hover:bg-accent-orange w-fit md:ml-auto" data-testid={`service-cta-${s.slug}`}>Quero saber mais <ArrowRight className="w-4 h-4" /></Link>
                    {s.ideal_for && (
                      <div className="mt-2 md:text-left w-full" data-testid={`service-ideal-${s.slug}`}>
                        <div className="text-xs uppercase tracking-widest text-accent-orange font-bold mb-2">{s.ideal_for_label || S.idealFor || "Ideal para quem:"}</div>
                        <div className="text-[13px] text-neutral-700 leading-relaxed border-l-2 border-accent-orange pl-3">{s.ideal_for}</div>
                      </div>
                    )}
                  </div>
                </div>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {recOpen && (
        <div className="fixed inset-0 z-[70] flex items-center justify-center p-4" data-testid="rec-modal">
          <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={() => setRecOpen(false)} />
          <div className="relative bg-white max-w-lg w-full p-8 rounded-xl">
            <h3 className="font-display text-2xl mb-2">Recomendador de Serviços</h3>
            <p className="text-sm text-neutral-500 mb-6">Responda 4 perguntas para receber uma recomendação.</p>
            {!recResult ? (<div className="space-y-4">
              <input data-testid="rec-type" placeholder="Tipo de empreendimento (ex.: vertical alto padrão)" className="w-full border border-black/15 px-4 py-3 rounded-md text-sm" value={recData.development_type} onChange={(e) => setRecData({...recData, development_type: e.target.value})} />
              <input data-testid="rec-objective" placeholder="Qual o objetivo principal?" className="w-full border border-black/15 px-4 py-3 rounded-md text-sm" value={recData.objective} onChange={(e) => setRecData({...recData, objective: e.target.value})} />
              <input data-testid="rec-location" placeholder="Cidade/Estado" className="w-full border border-black/15 px-4 py-3 rounded-md text-sm" value={recData.location} onChange={(e) => setRecData({...recData, location: e.target.value})} />
              <select data-testid="rec-moment" value={recData.moment} onChange={(e) => setRecData({...recData, moment: e.target.value})} className="w-full border border-black/15 px-4 py-3 rounded-md text-sm">
                <option value="pre">Pré-lançamento</option><option value="lancamento">Lançamento</option><option value="sustentacao">Sustentação</option><option value="crise">Crise / Estoque</option>
              </select>
              <button onClick={runRec} disabled={recLoading} data-testid="rec-submit" className="btn-sharp bg-black text-white rounded-full w-full justify-center hover:bg-accent-yellow hover:text-black transition-colors">{recLoading ? "Analisando..." : "Recomendar serviços"}</button>
            </div>) : (<div data-testid="rec-result">
              <div className="text-xs uppercase tracking-widest text-accent-orange mb-2">Recomendamos</div>
              <ul className="space-y-2 mb-4">{recResult.services?.map((s) => <li key={s} className="border-l-2 border-accent-yellow pl-3 text-sm">{s}</li>)}</ul>
              <p className="text-sm text-neutral-600 mb-6">{recResult.why}</p>
              <button onClick={() => { setRecOpen(false); navigate("/contato?intent=client"); }} className="btn-sharp bg-accent-yellow text-black rounded-full w-full justify-center hover:bg-black hover:text-white transition-colors">Falar com a Places</button>
            </div>)}
            <button onClick={() => setRecOpen(false)} className="absolute top-4 right-4 text-neutral-500" data-testid="rec-close">×</button>
          </div>
        </div>
      )}
    </>
  );
}
