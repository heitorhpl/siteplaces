import React, { useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { useContent } from "@/lib/content";
import { useLang } from "@/lib/lang";
import Reveal from "@/components/places/Reveal";
import AnimatedBlob from "@/components/places/AnimatedBlob";
import SEO from "@/components/places/SEO";
import { Search, X } from "lucide-react";

export default function Cases() {
  const { cases: CASES, case_categories: CASE_CATEGORIES } = useContent();
  const { t } = useLang();
  const P = t.pages || {};
  const [type, setType] = useState("");
  const [developer, setDeveloper] = useState("");
  const [year, setYear] = useState("");
  const [kw, setKw] = useState("");
  const [visible, setVisible] = useState(6);

  const developers = [...new Set(CASES.map((c) => c.developer))];
  const years = [...new Set(CASES.map((c) => c.year))].sort((a, b) => b - a);

  const filtered = useMemo(() => CASES.filter((c) => {
    if (type && !(c.categories || []).includes(type)) return false;
    if (developer && c.developer !== developer) return false;
    if (year && String(c.year) !== year) return false;
    if (kw && !`${c.title} ${c.developer} ${c.city} ${c.concept}`.toLowerCase().includes(kw.toLowerCase())) return false;
    return true;
  }), [type, developer, year, kw]);

  const clear = () => { setType(""); setDeveloper(""); setYear(""); setKw(""); };
  const first = filtered[0];
  const rest = filtered.slice(1, visible);

  return (
    <>
      <SEO
        title={P.casesTitle || "Cases"}
        description="Portfólio de cases da Places: lançamentos, alto padrão e retrofit. Resultados, direção criativa e narrativa em cada projeto imobiliário."
        focusKeyword="cases imobiliários"
        keywords={["portfólio imobiliário", "lançamentos", "cases de marketing imobiliário", "Places"]}
        breadcrumbs={[
          { name: "Home", url: typeof window !== "undefined" ? window.location.origin + "/" : "/" },
          { name: "Cases", url: typeof window !== "undefined" ? window.location.href : "/cases" },
        ]}
      />
      <section className="theme-light pt-36 pb-12 md:pt-44 grain relative overflow-hidden">
        <AnimatedBlob className="bg-accent-green top-10 left-0 w-[400px] h-[400px] opacity-30" />
        <div className="max-w-[1440px] mx-auto px-6 md:px-12 relative">
          <Reveal><div className="text-xs uppercase tracking-widest text-neutral-500 mb-4">{P.casesEyebrow || "Cases"}</div><h1 className="font-display text-5xl md:text-7xl lg:text-8xl leading-[0.95]">{P.casesTitle || "Conheça nosso legado."}</h1></Reveal>
        </div>
      </section>

      <section className="theme-light pb-24">
        <div className="max-w-[1440px] mx-auto px-6 md:px-12">
          <div className="border border-black/10 p-4 md:p-5 mb-10 flex flex-wrap items-center gap-3" data-testid="cases-filters">
            <select value={type} onChange={(e) => setType(e.target.value)} data-testid="filter-type" className="text-sm border border-black/15 px-3 py-2 rounded-md bg-white"><option value="">Tipo</option>{CASE_CATEGORIES.map((c) => <option key={c}>{c}</option>)}</select>
            <select value={developer} onChange={(e) => setDeveloper(e.target.value)} data-testid="filter-developer" className="text-sm border border-black/15 px-3 py-2 rounded-md bg-white"><option value="">Incorporadora</option>{developers.map((d) => <option key={d}>{d}</option>)}</select>
            <select value={year} onChange={(e) => setYear(e.target.value)} data-testid="filter-year" className="text-sm border border-black/15 px-3 py-2 rounded-md bg-white"><option value="">Ano</option>{years.map((y) => <option key={y}>{y}</option>)}</select>
            <div className="flex items-center gap-2 border border-black/15 rounded-md px-3 py-2 flex-1 min-w-[200px]"><Search className="w-4 h-4 text-neutral-500" /><input value={kw} onChange={(e) => setKw(e.target.value)} placeholder="Palavra-chave..." className="bg-transparent outline-none text-sm flex-1" data-testid="filter-kw" /></div>
            <button onClick={clear} data-testid="filter-clear" className="text-xs flex items-center gap-1 px-3 py-2 hover:bg-black/5 rounded-md"><X className="w-3 h-3" /> Limpar</button>
            <span className="text-xs text-neutral-500 ml-auto">{filtered.length} cases</span>
          </div>

          {first && (
            <Reveal>
              <Link to={`/cases/${first.slug}`} className="group block relative aspect-[16/9] overflow-hidden mb-6" data-testid={`case-feat-${first.slug}`}>
                <img src={first.cover} alt={first.title} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-700" loading="lazy" />
                <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent" />
                <div className="absolute bottom-0 left-0 p-6 md:p-10 text-white max-w-3xl"><div className="text-xs uppercase tracking-widest mb-2 text-accent-yellow">{(first.categories || []).join(" · ")}</div><div className="font-display text-3xl md:text-5xl">{first.title}</div><div className="text-sm opacity-80 mt-1">{first.developer} · {first.city}/{first.state} · {first.year}</div></div>
              </Link>
            </Reveal>
          )}

          <div className="grid md:grid-cols-2 gap-6">
            {rest.map((c, i) => (
              <Reveal key={c.slug} delay={i * 0.05}>
                <Link to={`/cases/${c.slug}`} className="group block" data-testid={`case-${c.slug}`}>
                  <div className="aspect-[4/3] overflow-hidden bg-neutral-200"><img src={c.cover} alt={c.title} loading="lazy" className="w-full h-full object-cover group-hover:scale-110 transition-transform duration-700" /></div>
                  <div className="pt-4 flex flex-wrap gap-2"><span className="text-xs uppercase tracking-widest text-neutral-500">{c.developer}</span><span className="text-xs text-neutral-400">· {c.year} · {c.city}/{c.state}</span></div>
                  <div className="font-display text-2xl mt-1">{c.title}</div>
                  <div className="text-xs text-neutral-500 mt-1">{(c.categories || []).join(" · ")}</div>
                </Link>
              </Reveal>
            ))}
          </div>

          {visible < filtered.length && (<div className="text-center mt-12"><button onClick={() => setVisible(visible + 6)} data-testid="load-more" className="btn-sharp bg-black text-white rounded-full hover:bg-accent-yellow hover:text-black">Carregar mais</button></div>)}
        </div>
      </section>
    </>
  );
}
