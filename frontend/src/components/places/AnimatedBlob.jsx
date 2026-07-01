import React from "react";
import { useContent } from "@/lib/content";

/**
 * Slowly drifting colored blur blob used for ambient background motion.
 * Speed is controlled by branding.blob_animation_speed_seconds (lower = faster).
 *
 * Drop-in replacement for `<div className="shape-blob ...">` — keeps the same
 * positioning props but adds gentle position+scale animation honoring
 * prefers-reduced-motion via CSS in globals.css.
 */
export default function AnimatedBlob({ className = "", style = {}, delay = 0 }) {
  const { branding = {} } = useContent();
  const duration = Math.max(8, Number(branding.blob_animation_speed_seconds) || 24);
  return (
    <div
      className={`shape-blob blob-anim ${className}`}
      style={{ ...style, animationDuration: `${duration}s`, animationDelay: `${delay}s` }}
      aria-hidden="true"
    />
  );
}
