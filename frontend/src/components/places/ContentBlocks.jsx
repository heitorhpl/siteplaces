import React from "react";
import VideoEmbed from "./VideoEmbed";

/**
 * Renderer for the CMS ContentBlocks (image/video/dual/gallery) with per-block vertical spacing.
 * Backwards compatible: if `blocks` is empty, the caller can fall back to legacy gallery grid.
 *
 * Design constraints:
 *  - Blocks fit the same width as the case cover (max-w-[1440px] with px-6/12 inherits from parent).
 *  - Videos always use VideoEmbed → aspect locked, YouTube-safe.
 *  - Gallery uses a masonry-ish CSS grid that reflows as items are added (Behance-style).
 */

function resolveSrc(u) {
  if (!u) return "";
  if (u.startsWith("http")) return u;
  if (u.startsWith("/api/media/")) return `${process.env.REACT_APP_BACKEND_URL || ""}${u}`;
  return u;
}

const isVideoUrl = (u) => !!u && (/\.(mp4|webm|mov|m4v)/i.test(u) || /youtu\.?be|vimeo/i.test(u) || u.startsWith("/api/media/"));

function renderItem(item) {
  if (!item || !item.src) return null;
  const kind = item.kind || (isVideoUrl(item.src) ? "video" : "image");
  if (kind === "video") return <VideoEmbed src={item.src} poster={item.poster} title={item.alt || ""} aspect="aspect-square" />;
  // gif and image both render as <img>. GIFs animate natively.
  return <img src={resolveSrc(item.src)} alt={item.alt || ""} loading="lazy" className="absolute inset-0 w-full h-full object-cover" />;
}

export default function ContentBlocks({ blocks }) {
  if (!Array.isArray(blocks) || blocks.length === 0) return null;
  return (
    <div data-testid="content-blocks-render">
      {blocks.map((b, i) => {
        const gap = { marginBottom: `${Number.isFinite(Number(b.spacing_px)) ? Number(b.spacing_px) : 24}px` };

        if (b.type === "image") {
          return (
            <div key={b.id || i} style={gap} data-testid={`cb-image-${i}`}>
              <img src={resolveSrc(b.src)} alt={b.alt || ""} loading="lazy" className="w-full h-auto" />
            </div>
          );
        }

        if (b.type === "video") {
          return (
            <div key={b.id || i} style={gap} data-testid={`cb-video-${i}`}>
              <VideoEmbed src={b.src} poster={b.poster} title={b.alt || ""} aspect="aspect-video" />
            </div>
          );
        }

        if (b.type === "dual") {
          const L = b.left || {}, R = b.right || {};
          return (
            <div key={b.id || i} style={gap} className="grid grid-cols-1 md:grid-cols-2 gap-2" data-testid={`cb-dual-${i}`}>
              {[L, R].map((side, j) => {
                if (!side.src) return <div key={j} className="aspect-video bg-neutral-100" />;
                if (side.kind === "video" || isVideoUrl(side.src)) {
                  return <VideoEmbed key={j} src={side.src} poster={side.poster} title={side.alt || ""} aspect="aspect-video" />;
                }
                return (
                  <div key={j} className="relative aspect-video overflow-hidden">
                    <img src={resolveSrc(side.src)} alt={side.alt || ""} loading="lazy" className="absolute inset-0 w-full h-full object-cover" />
                  </div>
                );
              })}
            </div>
          );
        }

        if (b.type === "gallery") {
          const items = Array.isArray(b.items) ? b.items : [];
          if (items.length === 0) return null;
          // Adaptive column count so items shrink in height as more are added (Behance-style).
          // 1 item → 1 col (large), 2 → 2, 3 → 3, 4-6 → 3, 7+ → 4.
          const cols = items.length === 1 ? "grid-cols-1" : items.length === 2 ? "grid-cols-2" : items.length <= 6 ? "grid-cols-2 md:grid-cols-3" : "grid-cols-2 md:grid-cols-4";
          return (
            <div key={b.id || i} style={gap} className={`grid gap-2 ${cols}`} data-testid={`cb-gallery-${i}`}>
              {items.map((it, k) => (
                <div key={k} className="relative aspect-square overflow-hidden bg-neutral-100">
                  {renderItem(it)}
                </div>
              ))}
            </div>
          );
        }

        return null;
      })}
    </div>
  );
}
