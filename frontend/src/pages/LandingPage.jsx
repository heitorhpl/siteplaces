import React, { useEffect, useState, useMemo } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { Helmet } from "react-helmet-async";
import axios from "axios";
import DOMPurify from "dompurify";
import * as Icons from "lucide-react";
import { FileText, MessageCircle, Loader2, ArrowRight, Play, Volume2, Send } from "lucide-react";
import NotFound from "@/pages/NotFound";

/**
 * LandingPage — renderer público de LPs criadas via CMS.
 *
 * Sob a hood:
 *   - GET /api/lp/:slug — retorna doc completo (só se published=true).
 *   - Cada tipo de bloco tem seu próprio componente puro.
 *   - Formulários POST-ão em /api/lp/:slug/submit com `values` + UTM
 *     (extraído da querystring) + referrer, cai em cms_lp_submissions e
 *     também em cms_leads pra pipeline de vendas.
 *   - HTML de blocos richtext / html custom é sanitizado (DOMPurify).
 */

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

function resolveSrc(u) {
  if (!u) return "";
  if (u.startsWith("http")) return u;
  if (u.startsWith("/api/media/")) return `${process.env.REACT_APP_BACKEND_URL}${u}`;
  return u;
}

/** Extrai UTMs da URL corrente para atrelar a cada submission. */
function collectUTM() {
  const q = new URLSearchParams(window.location.search);
  const out = {};
  for (const key of ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "gclid", "fbclid"]) {
    const v = q.get(key);
    if (v) out[key] = v;
  }
  return out;
}

const BG_CLASSES = {
  white: "bg-white text-black",
  neutral: "bg-neutral-100 text-black",
  black: "bg-black text-white",
  orange: "bg-accent-orange text-white",
  yellow: "bg-accent-yellow text-black",
};

export default function LandingPage() {
  const { slug } = useParams();
  const [lp, setLp] = useState(null);
  const [status, setStatus] = useState("loading"); // loading | ok | 404
  const utm = useMemo(() => (typeof window !== "undefined" ? collectUTM() : {}), []);

  useEffect(() => {
    axios.get(`${API}/lp/${slug}`)
      .then(({ data }) => { setLp(data); setStatus("ok"); })
      .catch(() => setStatus("404"));
  }, [slug]);

  if (status === "loading") {
    return (
      <div className="min-h-screen flex items-center justify-center bg-white">
        <Loader2 className="w-6 h-6 animate-spin text-neutral-400" />
      </div>
    );
  }
  if (status === "404" || !lp) return <NotFound />;

  const siteUrl = "https://agenciaplaces.com.br";
  const canonical = `${siteUrl}/lp/${lp.slug}`;
  const seoTitle = lp.meta_title || lp.title || "Places";
  const seoDesc = lp.meta_description || lp.description || "";
  const seoImage = lp.og_image || `${siteUrl}/og-default.jpg`;

  return (
    <div className="lp-root min-h-screen bg-white" data-testid={`lp-${lp.slug}`}>
      <Helmet prioritizeSeoTags>
        <title>{seoTitle}</title>
        <meta name="description" content={seoDesc} />
        <link rel="canonical" href={canonical} />
        <meta name="robots" content={lp.noindex ? "noindex, nofollow" : "index, follow, max-image-preview:large"} />
        <meta property="og:type" content="website" />
        <meta property="og:title" content={seoTitle} />
        <meta property="og:description" content={seoDesc} />
        <meta property="og:image" content={seoImage} />
        <meta property="og:url" content={canonical} />
        <meta name="twitter:card" content="summary_large_image" />
        <meta name="twitter:title" content={seoTitle} />
        <meta name="twitter:description" content={seoDesc} />
        <meta name="twitter:image" content={seoImage} />
        {lp.favicon && <link rel="icon" href={resolveSrc(lp.favicon)} />}

        {/* Tracking */}
        {lp.ga_id && (
          <script async src={`https://www.googletagmanager.com/gtag/js?id=${lp.ga_id}`} />
        )}
        {lp.ga_id && (
          <script>{`
            window.dataLayer = window.dataLayer || [];
            function gtag(){dataLayer.push(arguments);}
            gtag('js', new Date()); gtag('config', '${lp.ga_id}');
          `}</script>
        )}
        {lp.meta_pixel_id && (
          <script>{`
            !function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');
            fbq('init', '${lp.meta_pixel_id}');fbq('track','PageView');
          `}</script>
        )}
        {lp.gtm_id && (
          <script>{`
            (function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start': new Date().getTime(),event:'gtm.js'});var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);})(window,document,'script','dataLayer','${lp.gtm_id}');
          `}</script>
        )}
      </Helmet>

      {(lp.blocks || []).map((b, i) => (
        <Block key={b.id || i} block={b} slug={lp.slug} utm={utm} />
      ))}
    </div>
  );
}

/* ============ Block dispatcher ============ */
function Block({ block, slug, utm }) {
  const gap = { paddingTop: block.spacing_px ?? 0 };
  const bgClass = BG_CLASSES[block.bg] || "";
  switch (block.type) {
    case "hero":        return <HeroBlock block={block} />;
    case "richtext":    return <div style={gap} className={bgClass}><RichBlock block={block} /></div>;
    case "image":       return <div style={gap} className={bgClass}><ImageBlock block={block} /></div>;
    case "gallery":     return <div style={gap} className={bgClass}><GalleryBlock block={block} /></div>;
    case "video":       return <div style={gap} className={bgClass}><VideoBlock block={block} /></div>;
    case "features":    return <div style={gap} className={bgClass}><FeaturesBlock block={block} /></div>;
    case "testimonial": return <div style={gap} className={bgClass}><TestimonialBlock block={block} /></div>;
    case "form":        return <div style={gap} className={bgClass}><FormBlock block={block} slug={slug} utm={utm} /></div>;
    case "cta":         return <div style={gap} className={bgClass}><CtaBlock block={block} /></div>;
    case "spacer":      return <div style={{ height: block.height_px || 60 }} className={BG_CLASSES[block.bg] || "bg-white"} />;
    case "divider":     return <DividerBlock block={block} />;
    case "html":        return <div style={gap} className={bgClass}><HtmlBlock block={block} /></div>;
    case "stats":       return <div style={gap} className={bgClass}><StatsBlock block={block} /></div>;
    default: return null;
  }
}

/* ============ Blocks ============ */
function HeroBlock({ block }) {
  const isDark = (block.text_color || "white") === "white";
  const overlay = block.overlay_opacity ?? 0.4;
  return (
    <section
      className="relative w-full flex items-center overflow-hidden"
      style={{ minHeight: block.height || "70vh" }}
      data-testid="lp-hero"
    >
      {block.video_url ? (
        <video autoPlay muted loop playsInline className="absolute inset-0 w-full h-full object-cover">
          <source src={resolveSrc(block.video_url)} type="video/mp4" />
        </video>
      ) : block.image ? (
        <img src={resolveSrc(block.image)} alt="" className="absolute inset-0 w-full h-full object-cover" />
      ) : (
        <div className="absolute inset-0 bg-gradient-to-br from-accent-orange to-accent-yellow" />
      )}
      <div className="absolute inset-0" style={{ backgroundColor: `rgba(0,0,0,${overlay})` }} />
      <div className={`relative z-10 max-w-5xl mx-auto px-6 md:px-12 py-24 md:py-32 ${isDark ? "text-white" : "text-black"}`}>
        {block.title && <h1 className="font-display text-5xl md:text-7xl leading-[0.95] max-w-4xl">{block.title}</h1>}
        {block.subtitle && <p className="mt-6 text-lg md:text-xl max-w-2xl opacity-90">{block.subtitle}</p>}
        {block.cta_label && (
          <a
            href={block.cta_link || "#form"}
            data-testid="lp-hero-cta"
            className="inline-flex items-center gap-2 mt-8 bg-accent-yellow text-black font-semibold text-sm px-8 py-4 rounded-full hover:bg-white transition-colors"
          >
            {block.cta_label} <ArrowRight className="w-4 h-4" />
          </a>
        )}
      </div>
    </section>
  );
}

function RichBlock({ block }) {
  const width = block.max_width === "prose" ? "max-w-3xl" : block.max_width === "wide" ? "max-w-5xl" : "max-w-none";
  const align = block.align === "center" ? "text-center mx-auto" : "text-left";
  const html = useMemo(() => DOMPurify.sanitize(block.html || ""), [block.html]);
  return (
    <div className={`px-6 md:px-12 py-12 ${width} ${align} mx-auto`}>
      <div className="lp-rich prose prose-lg max-w-none" dangerouslySetInnerHTML={{ __html: html }} />
    </div>
  );
}

function ImageBlock({ block }) {
  const width = block.max_width === "prose" ? "max-w-3xl" : block.max_width === "wide" ? "max-w-6xl" : "max-w-none";
  return (
    <figure className={`px-6 md:px-12 py-8 ${width} mx-auto`}>
      {block.src && <img src={resolveSrc(block.src)} alt={block.alt || ""} loading="lazy" className="w-full h-auto rounded" />}
      {block.caption && <figcaption className="text-xs text-center text-neutral-500 mt-2">{block.caption}</figcaption>}
    </figure>
  );
}

function GalleryBlock({ block }) {
  const cols = block.columns || 3;
  const gridCols = `grid-cols-2 md:grid-cols-${cols}`;
  return (
    <div className="px-6 md:px-12 py-12 max-w-6xl mx-auto">
      <div className={`grid ${gridCols} gap-3`}>
        {(block.images || []).map((img, i) => (
          <figure key={i}>
            {img.src && <img src={resolveSrc(img.src)} alt={img.alt || ""} loading="lazy" className="w-full aspect-square object-cover rounded" />}
            {img.caption && <figcaption className="text-[10px] text-neutral-500 mt-1">{img.caption}</figcaption>}
          </figure>
        ))}
      </div>
    </div>
  );
}

function VideoBlock({ block }) {
  const url = block.url || "";
  const yt = url.match(/(?:youtu\.be\/|youtube\.com\/(?:watch\?v=|embed\/|v\/))([^?&\s]+)/i);
  const vimeo = url.match(/vimeo\.com\/(\d+)/i);
  return (
    <div className="px-6 md:px-12 py-12 max-w-5xl mx-auto">
      <div className="aspect-video overflow-hidden rounded bg-black">
        {yt ? (
          <iframe src={`https://www.youtube.com/embed/${yt[1]}`} className="w-full h-full" allowFullScreen title={block.caption || "Video"} />
        ) : vimeo ? (
          <iframe src={`https://player.vimeo.com/video/${vimeo[1]}`} className="w-full h-full" allowFullScreen title={block.caption || "Video"} />
        ) : url ? (
          <video src={url} controls className="w-full h-full" />
        ) : (
          <div className="flex items-center justify-center text-white/70">Configure a URL do vídeo.</div>
        )}
      </div>
      {block.caption && <p className="text-xs text-center text-neutral-500 mt-2">{block.caption}</p>}
    </div>
  );
}

function FeaturesBlock({ block }) {
  const cols = block.columns || 3;
  const gridCols = `md:grid-cols-${cols}`;
  return (
    <div className="px-6 md:px-12 py-16 max-w-6xl mx-auto">
      {(block.title || block.subtitle) && (
        <div className="text-center mb-10">
          {block.title && <h2 className="font-display text-3xl md:text-5xl">{block.title}</h2>}
          {block.subtitle && <p className="text-neutral-500 mt-3 max-w-2xl mx-auto">{block.subtitle}</p>}
        </div>
      )}
      <div className={`grid grid-cols-1 ${gridCols} gap-8`}>
        {(block.items || []).map((it, i) => {
          const IconCmp = Icons[toPascal(it.icon || "star")] || Icons.Star;
          return (
            <div key={i} className="text-center md:text-left">
              <IconCmp className="w-8 h-8 mb-3 text-accent-orange" />
              {it.title && <h3 className="font-display text-xl mb-1">{it.title}</h3>}
              {it.description && <p className="text-sm text-neutral-600">{it.description}</p>}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function toPascal(s) { return String(s).replace(/(^|-|_)(\w)/g, (_, __, c) => c.toUpperCase()); }

function TestimonialBlock({ block }) {
  return (
    <div className="px-6 md:px-12 py-16 max-w-5xl mx-auto space-y-10">
      {(block.items || []).map((it, i) => (
        <blockquote key={i} className="border-l-4 border-accent-orange pl-6">
          <p className="text-xl md:text-2xl font-display italic leading-relaxed">"{it.quote}"</p>
          <footer className="mt-4 flex items-center gap-3">
            {it.avatar && <img src={resolveSrc(it.avatar)} alt="" className="w-10 h-10 rounded-full object-cover" />}
            <div className="text-sm">
              <div className="font-semibold">{it.author}</div>
              {it.role && <div className="text-xs text-neutral-500">{it.role}</div>}
            </div>
          </footer>
        </blockquote>
      ))}
    </div>
  );
}

function FormBlock({ block, slug, utm }) {
  const [values, setValues] = useState({});
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");

  const set = (name, v) => setValues((s) => ({ ...s, [name]: v }));

  const submit = async (e) => {
    e.preventDefault();
    setSending(true); setError("");
    try {
      await axios.post(`${API}/lp/${slug}/submit`, {
        form_id: block.form_id || "default",
        values,
        utm,
        referrer: document.referrer,
      });
      setSent(true);
      // Fire tracking events if available
      if (window.gtag) window.gtag("event", "generate_lead", { form_id: block.form_id });
      if (window.fbq) window.fbq("track", "Lead");
    } catch (err) {
      setError(err?.response?.data?.detail || "Erro ao enviar. Tente novamente.");
    } finally {
      setSending(false);
    }
  };

  return (
    <div id={block.form_id || "form"} className="px-6 md:px-12 py-16 max-w-2xl mx-auto scroll-mt-24" data-testid={`lp-form-${block.form_id || "default"}`}>
      {(block.title || block.subtitle) && (
        <div className="text-center mb-8">
          {block.title && <h2 className="font-display text-3xl md:text-5xl">{block.title}</h2>}
          {block.subtitle && <p className="text-neutral-500 mt-3">{block.subtitle}</p>}
        </div>
      )}
      {sent ? (
        <div className="text-center py-12 border border-green-200 bg-green-50 rounded-md">
          <div className="text-3xl mb-2">✓</div>
          <p className="text-lg font-semibold">{block.thank_you || "Obrigado! Retornaremos em breve."}</p>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          {(block.fields || []).map((f, i) => (
            <div key={i}>
              <label className="block text-xs font-semibold uppercase tracking-widest text-neutral-600 mb-1">
                {f.label}{f.required && <span className="text-red-500 ml-0.5">*</span>}
              </label>
              {f.type === "textarea" ? (
                <textarea rows={4} required={f.required} placeholder={f.placeholder}
                  value={values[f.name] || ""} onChange={(e) => set(f.name, e.target.value)}
                  className="w-full border border-black/20 px-3 py-2.5 rounded focus:border-black outline-none" />
              ) : f.type === "select" ? (
                <select required={f.required} value={values[f.name] || ""} onChange={(e) => set(f.name, e.target.value)}
                  className="w-full border border-black/20 px-3 py-2.5 rounded focus:border-black outline-none">
                  <option value="">{f.placeholder || "Selecione…"}</option>
                  {(f.options || []).map((o) => <option key={o} value={o}>{o}</option>)}
                </select>
              ) : f.type === "checkbox" ? (
                <label className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={!!values[f.name]} onChange={(e) => set(f.name, e.target.checked)} required={f.required} />
                  {f.placeholder || f.label}
                </label>
              ) : (
                <input type={f.type || "text"} required={f.required} placeholder={f.placeholder}
                  value={values[f.name] || ""} onChange={(e) => set(f.name, e.target.value)}
                  className="w-full border border-black/20 px-3 py-2.5 rounded focus:border-black outline-none" />
              )}
            </div>
          ))}
          {error && <div className="text-sm text-red-500">{error}</div>}
          <button type="submit" disabled={sending} data-testid="lp-form-submit"
            className="w-full bg-black text-white font-semibold text-sm px-6 py-4 rounded-full hover:bg-accent-orange disabled:opacity-50 flex items-center justify-center gap-2">
            {sending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
            {sending ? "Enviando…" : (block.submit_label || "Enviar")}
          </button>
        </form>
      )}
    </div>
  );
}

function CtaBlock({ block }) {
  return (
    <div className="px-6 md:px-12 py-16 max-w-4xl mx-auto text-center">
      {block.title && <h2 className="font-display text-3xl md:text-5xl">{block.title}</h2>}
      {block.subtitle && <p className="text-neutral-500 mt-3 mb-8 max-w-2xl mx-auto">{block.subtitle}</p>}
      <div className="flex flex-wrap justify-center gap-3 mt-6">
        {(block.buttons || []).map((b, i) => {
          const url = b.is_whatsapp
            ? `https://wa.me/${(b.whatsapp_phone || "").replace(/\D/g, "")}${b.whatsapp_message ? `?text=${encodeURIComponent(b.whatsapp_message)}` : ""}`
            : b.link || "#";
          const styles = {
            primary: "bg-black text-white hover:bg-accent-orange",
            yellow: "bg-accent-yellow text-black hover:bg-black hover:text-white",
            orange: "bg-accent-orange text-white hover:bg-black",
            whatsapp: "bg-[#25D366] text-white hover:bg-[#128C7E]",
            outline: "border-2 border-black text-black hover:bg-black hover:text-white",
          };
          return (
            <a key={i} href={url} target={b.is_whatsapp || (b.link || "").startsWith("http") ? "_blank" : undefined} rel="noopener noreferrer"
              data-testid={`lp-cta-btn-${i}`}
              className={`inline-flex items-center gap-2 font-semibold text-sm px-8 py-4 rounded-full transition-colors ${styles[b.style] || styles.primary}`}>
              {b.is_whatsapp && <MessageCircle className="w-4 h-4" />}
              {b.label}
            </a>
          );
        })}
      </div>
    </div>
  );
}

function DividerBlock({ block }) {
  const style = block.style === "dashed" ? "border-dashed" : block.style === "thick" ? "border-t-4" : "border-t";
  return (
    <div className="px-6 md:px-12 max-w-5xl mx-auto py-4">
      <hr className={`${style}`} style={{ borderColor: block.color || "rgba(0,0,0,0.12)" }} />
    </div>
  );
}

function HtmlBlock({ block }) {
  const html = useMemo(() => DOMPurify.sanitize(block.html || "", { ADD_TAGS: ["iframe"], ADD_ATTR: ["allow", "allowfullscreen", "frameborder", "scrolling"] }), [block.html]);
  return <div className="px-6 md:px-12 py-8 max-w-5xl mx-auto" dangerouslySetInnerHTML={{ __html: html }} />;
}

function StatsBlock({ block }) {
  const cols = block.columns || 3;
  return (
    <div className="px-6 md:px-12 py-16 max-w-6xl mx-auto">
      <div className={`grid grid-cols-2 md:grid-cols-${cols} gap-6`}>
        {(block.items || []).map((s, i) => (
          <div key={i} className="text-center">
            <div className="font-display text-4xl md:text-6xl">
              {s.value}<span className="text-2xl align-top ml-1">{s.suffix}</span>
            </div>
            <div className="text-xs uppercase tracking-widest text-neutral-500 mt-1">{s.label}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
