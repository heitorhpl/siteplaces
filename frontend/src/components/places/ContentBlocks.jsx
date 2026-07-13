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
              <div key={b.id || i} style={gap} className="flex flex-col md:flex-row gap-2 items-stretch" data-testid={`cb-dual-${i}`}>
                {[L, R].map((side, j) => {
                  if (!side.src) return <div key={j} className="flex-1 aspect-[4/3] bg-neutral-100" />;
                  if (side.kind === "video" || isVideoUrl(side.src)) {
                    return <div key={j} className="flex-1"><VideoEmbed src={side.src} poster={side.poster} title={side.alt || ""} aspect="aspect-video" /></div>;
                  }
                  return (
                    <button
                      key={j}
                      type="button"
                      onClick={() => openLightbox(side.src, side.alt || "")}
                      className="group flex-1 overflow-hidden md:h-[320px] block"
                      title={side.alt || ""}
                    >
                      <img
                        src={resolveSrc(side.src)}
                        alt={side.alt || ""}
                        title={side.alt || ""}
                        loading="lazy"
                        className="w-full h-full md:object-cover object-contain transition-transform duration-500 group-hover:scale-[1.02]"
                      />
                    </button>
                  );
                })}
              </div>
            );
          }

          if (b.type === "gallery") {
            const items = Array.isArray(b.items) ? b.items : [];
            if (items.length === 0) return null;
            // Justified gallery — Behance/Unsplash style. Each row fills the container
            // width; items keep their natural aspect ratio. We compute per-item
            // aspect (video = 16/9; images use naturalWidth/Height via onLoad) and
            // set flex-grow proportional so rows expand to full width.
            return (
              <div key={b.id || i} style={gap} className="flex flex-wrap gap-2" data-testid={`cb-gallery-${i}`}>
                {items.map((it, k) => {
                  if (!it || !it.src) return null;
                  const isVideo = it.kind === "video" || isVideoUrl(it.src);
                  return (
                    <JustifiedGalleryItem
                      key={k}
                      item={it}
                      isVideo={isVideo}
                      onOpenLightbox={openLightbox}
                    />
                  );
                })}
                {/* Ghost item — absorbs whitespace on the LAST row so orphaned
                    items stay at their natural size (flex-basis) instead of
                    stretching to fill the whole row width. Uses a huge flex-grow
                    so it dominates over the per-item ratio-based grow on rows
                    that don't already fill 100%. */}
                <div aria-hidden style={{ flex: "999 0 0", height: 0 }} />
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

/**
 * Single item inside a justified gallery. Videos have a fixed 16:9 aspect; images
 * detect their natural aspect ratio on load. The flex properties expand each row
 * to fill the container width while preserving item aspect.
 */
function JustifiedGalleryItem({ item, isVideo, onOpenLightbox }) {
  const [ratio, setRatio] = React.useState(isVideo ? 16 / 9 : 4 / 3);
  const targetH = 240; // px — grows on wide screens, shrinks on mobile via CSS
  // flex: <grow> <shrink> <basis>
  //   grow=ratio → items with wider aspect take more space
  //   shrink=1   → allow shrinking on very small screens
  //   basis=ratio*targetH → natural width at target height
  const flex = `${ratio} 1 ${Math.round(ratio * targetH)}px`;
  const boxStyle = { flex, height: `min(${targetH}px, 32vh)`, minWidth: 120 };

  if (isVideo) {
    return (
      <div className="overflow-hidden bg-black rounded-sm" style={boxStyle} data-testid="cb-gallery-item">
        <VideoEmbed src={item.src} poster={item.poster} title={item.alt || ""} aspect="aspect-video" className="w-full h-full" />
      </div>
    );
  }
  return (
    <button
      type="button"
      onClick={() => onOpenLightbox(item.src, item.alt || "")}
      className="group overflow-hidden bg-neutral-100 rounded-sm"
      style={boxStyle}
      title={item.alt || ""}
      data-testid="cb-gallery-item"
    >
      <img
        src={resolveSrc(item.src)}
        alt={item.alt || ""}
        title={item.alt || ""}
        loading="lazy"
        onLoad={(e) => {
          const w = e.currentTarget.naturalWidth;
          const h = e.currentTarget.naturalHeight;
          if (w && h) setRatio(w / h);
        }}
        className="w-full h-full object-cover block transition-transform duration-500 group-hover:scale-[1.02]"
      />
    </button>
  );
}

