import React, { useState } from "react";
import DOMPurify from "dompurify";
import VideoEmbed from "./VideoEmbed";
import Lightbox from "./Lightbox";
import { Quote as QuoteIcon } from "lucide-react";
import { INSIGHT_PALETTE } from "@/admin/components/InsightBlocksEditor";

/**
 * Public renderer for Insight article body blocks.
 * See /app/frontend/src/admin/components/InsightBlocksEditor.jsx for the
 * matching editor and block schemas.
 */

function resolveSrc(u) {
  if (!u) return "";
  if (u.startsWith("http")) return u;
  if (u.startsWith("/api/media/")) return `${process.env.REACT_APP_BACKEND_URL || ""}${u}`;
  return u;
}

const RICHTEXT_OPTS = {
  ALLOWED_TAGS: ["p","h2","h3","h4","strong","em","u","a","ul","ol","li","br","code","blockquote","span"],
  ALLOWED_ATTR: ["href","target","rel","class","style"],
  ALLOWED_URI_REGEXP: /^(?:https?:|mailto:|\/)/i,
};

const paletteFor = (key) => INSIGHT_PALETTE.find((c) => c.key === key) || INSIGHT_PALETTE[0];

export default function InsightBlocks({ blocks }) {
  const [lightbox, setLightbox] = useState(null);
  if (!Array.isArray(blocks) || blocks.length === 0) return null;

  return (
    <>
      <div data-testid="insight-blocks-render">
        {blocks.map((b, i) => {
          const gap = { marginBottom: `${Number.isFinite(Number(b.spacing_px)) ? Number(b.spacing_px) : 24}px` };

          if (b.type === "richtext") {
            const safe = DOMPurify.sanitize(b.html || "", RICHTEXT_OPTS);
            return (
              <div key={b.id || i} style={gap} data-testid={`ib-richtext-${i}`}>
                <div className="article-content" dangerouslySetInnerHTML={{ __html: safe }} />
              </div>
            );
          }

          if (b.type === "youtube") {
            if (!b.url) return null;
            return (
              <figure key={b.id || i} style={gap} data-testid={`ib-youtube-${i}`}>
                <VideoEmbed src={b.url} title={b.caption || ""} aspect="aspect-video" />
                {b.caption && <figcaption className="text-xs text-neutral-500 mt-2 italic">{b.caption}</figcaption>}
              </figure>
            );
          }

          if (b.type === "image") {
            if (!b.src) return null;
            return (
              <figure key={b.id || i} style={gap} data-testid={`ib-image-${i}`}>
                <button type="button"
                  onClick={() => setLightbox({ src: resolveSrc(b.src), alt: b.alt || "" })}
                  className="group block w-full text-left"
                  title={b.alt || ""}>
                  <img src={resolveSrc(b.src)} alt={b.alt || ""} loading="lazy"
                    className="w-full h-auto block transition-transform duration-500 group-hover:scale-[1.01]" />
                </button>
                {b.caption && <figcaption className="text-xs text-neutral-500 mt-2 italic">{b.caption}</figcaption>}
              </figure>
            );
          }

          if (b.type === "colored_list") {
            const c = paletteFor(b.color_key);
            const items = Array.isArray(b.items) ? b.items.filter(Boolean) : [];
            if (items.length === 0 && !b.title) return null;
            return (
              <div key={b.id || i} style={{ ...gap, background: c.bg, color: c.text }}
                className="p-6 md:p-8 rounded-md" data-testid={`ib-colored-list-${i}`}>
                {b.title && <div className="font-display text-2xl md:text-3xl mb-4">{b.title}</div>}
                <ul className="space-y-2.5">
                  {items.map((it, k) => (
                    <li key={k} className="flex gap-3 text-base md:text-lg leading-snug">
                      <span className="font-display shrink-0 opacity-70">{String(k + 1).padStart(2, "0")}</span>
                      <span>{it}</span>
                    </li>
                  ))}
                </ul>
              </div>
            );
          }

          if (b.type === "quote") {
            if (!b.text) return null;
            return (
              <blockquote key={b.id || i} style={gap} data-testid={`ib-quote-${i}`}
                className="my-6 border-l-4 border-accent-yellow pl-5 md:pl-8">
                <QuoteIcon className="w-6 h-6 md:w-8 md:h-8 text-accent-yellow mb-3" />
                <p className="font-display text-2xl md:text-4xl leading-[1.15] text-black">{b.text}</p>
                {b.author && <footer className="mt-4 text-sm text-neutral-500">— {b.author}</footer>}
              </blockquote>
            );
          }

          if (b.type === "audio") {
            if (!b.src) return null;
            return (
              <div key={b.id || i} style={gap} data-testid={`ib-audio-${i}`}
                className="bg-neutral-50 border border-black/10 rounded-md p-4 md:p-5">
                {b.title && <div className="text-sm font-semibold mb-2 text-black">{b.title}</div>}
                <audio controls src={resolveSrc(b.src)} className="w-full" preload="none" />
              </div>
            );
          }

          return null;
        })}
      </div>
      {lightbox && <Lightbox src={lightbox.src} alt={lightbox.alt} onClose={() => setLightbox(null)} />}
    </>
  );
}
