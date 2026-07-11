import React, { useState } from "react";
import VideoEmbed from "./VideoEmbed";
import Lightbox from "./Lightbox";

/**
 * Renderer for the CMS ContentBlocks (image/video/dual/gallery/text) with per-block spacing.
 * - Images preserve their natural aspect (no crop) and are click-to-expand (lightbox).
 * - Videos preserve their aspect too.
 * - Every media element carries a `title` (tooltip) matching its alt text.
 * - New "text" block supports rich formatting + custom Google Font (from CMS).
 */

function resolveSrc(u) {
  if (!u) return "";
  if (u.startsWith("http")) return u;
  if (u.startsWith("/api/media/")) return `${process.env.REACT_APP_BACKEND_URL || ""}${u}`;
  return u;
}

const isVideoUrl = (u) => !!u && (/\.(mp4|webm|mov|m4v)/i.test(u) || /youtu\.?be|vimeo/i.test(u) || (u.startsWith("/api/media/") && /\.(mp4|webm|mov|m4v)/i.test(u)));

// Load a Google Font on-demand and cache it globally.
const loadedFonts = new Set();
function ensureGoogleFont(family) {
  if (!family || loadedFonts.has(family)) return;
  const id = `gfont-${family.replace(/\s+/g, "-")}`;
  if (document.getElementById(id)) { loadedFonts.add(family); return; }
  const link = document.createElement("link");
  link.id = id;
  link.rel = "stylesheet";
  link.href = `https://fonts.googleapis.com/css2?family=${encodeURIComponent(family)}:ital,wght@0,300;0,400;0,500;0,600;0,700;0,800;1,300;1,400;1,500;1,600;1,700&display=swap`;
  document.head.appendChild(link);
  loadedFonts.add(family);
}

export default function ContentBlocks({ blocks }) {
  const [lightbox, setLightbox] = useState(null); // { src, alt }
  if (!Array.isArray(blocks) || blocks.length === 0) return null;

  const openLightbox = (src, alt) => setLightbox({ src: resolveSrc(src), alt: alt || "" });
  const clickableImg = (src, alt, extraCls = "") => (
    <button
      type="button"
      onClick={() => openLightbox(src, alt)}
      className={`group block w-full text-left ${extraCls}`}
      data-testid="cb-image-btn"
      title={alt || ""}
    >
      <img
        src={resolveSrc(src)}
        alt={alt || ""}
        title={alt || ""}
        loading="lazy"
        className="w-full h-auto block transition-transform duration-500 group-hover:scale-[1.01]"
      />
    </button>
  );

  return (
    <>
      <div data-testid="content-blocks-render">
        {blocks.map((b, i) => {
          const gap = { marginBottom: `${Number.isFinite(Number(b.spacing_px)) ? Number(b.spacing_px) : 24}px` };

          if (b.type === "text") {
            if (b.font_family) ensureGoogleFont(b.font_family);
            const style = {
              fontFamily: b.font_family ? `'${b.font_family}', serif` : undefined,
              fontSize: b.font_size_px ? `${b.font_size_px}px` : undefined,
              fontWeight: b.font_weight || undefined,
              fontStyle: b.italic ? "italic" : undefined,
              textAlign: b.align || undefined,
              color: b.color || undefined,
              lineHeight: b.line_height || 1.5,
              letterSpacing: b.letter_spacing_em ? `${b.letter_spacing_em}em` : undefined,
              textTransform: b.uppercase ? "uppercase" : undefined,
              textDecoration: b.underline ? "underline" : undefined,
            };
            return (
              <div key={b.id || i} style={gap} data-testid={`cb-text-${i}`}>
                <div style={style} className="whitespace-pre-wrap" dangerouslySetInnerHTML={{ __html: b.html || (b.text || "").replace(/\n/g, "<br/>") }} />
              </div>
            );
          }

          if (b.type === "image") {
            return (
              <div key={b.id || i} style={gap} data-testid={`cb-image-${i}`}>
                {clickableImg(b.src, b.alt)}
              </div>
            );
          }

          if (b.type === "video") {
            return (
              <div key={b.id || i} style={gap} data-testid={`cb-video-${i}`}>
                <VideoEmbed src={b.src} poster={b.poster} title={b.alt || ""} aspect={b.aspect || "aspect-video"} preserveAspect={!b.aspect} />
              </div>
            );
          }

          if (b.type === "dual") {
            const L = b.left || {}, R = b.right || {};
            return (
              <div key={b.id || i} style={gap} className="grid grid-cols-1 md:grid-cols-2 gap-2 items-start" data-testid={`cb-dual-${i}`}>
                {[L, R].map((side, j) => {
                  if (!side.src) return <div key={j} className="aspect-[4/3] bg-neutral-100" />;
                  if (side.kind === "video" || isVideoUrl(side.src)) {
                    return <VideoEmbed key={j} src={side.src} poster={side.poster} title={side.alt || ""} aspect="aspect-video" />;
                  }
                  return clickableImg(side.src, side.alt);
                })}
              </div>
            );
          }

          if (b.type === "gallery") {
            const items = Array.isArray(b.items) ? b.items : [];
            if (items.length === 0) return null;
            // Masonry-style: preserves each image's own aspect ratio via CSS columns.
            // Columns adapt: 1 → 1, 2 → 2, 3+ → 3 on desktop.
            const colsCls = items.length === 1 ? "columns-1" : items.length === 2 ? "columns-1 md:columns-2" : "columns-1 md:columns-2 lg:columns-3";
            return (
              <div key={b.id || i} style={gap} className={`${colsCls} gap-2 [&>*]:mb-2 [&>*]:break-inside-avoid`} data-testid={`cb-gallery-${i}`}>
                {items.map((it, k) => {
                  if (!it || !it.src) return null;
                  if (it.kind === "video" || isVideoUrl(it.src)) {
                    return <div key={k}><VideoEmbed src={it.src} poster={it.poster} title={it.alt || ""} aspect="aspect-video" /></div>;
                  }
                  return <div key={k}>{clickableImg(it.src, it.alt)}</div>;
                })}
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
