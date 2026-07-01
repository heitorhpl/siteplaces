import React from "react";
import { useContent } from "@/lib/content";
import { Linkedin, Share2, Twitter, Copy } from "lucide-react";
import { toast } from "sonner";

/** Author bio block + LinkedIn share button for the end of an insight post. */
export default function InsightAuthor({ insight }) {
  const { author_bios = [] } = useContent();
  const fallback = { name: insight?.author || "", role: insight?.role || "", bio: "", linkedin: "", photo: "" };
  const matched = author_bios.find((a) => a?.name && insight?.author && a.name.toLowerCase().trim() === insight.author.toLowerCase().trim());
  const author = { ...fallback, ...(matched || {}) };

  const pageUrl = typeof window !== "undefined" ? window.location.href : "";
  const liShare = `https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(pageUrl)}`;
  const twShare = `https://twitter.com/intent/tweet?text=${encodeURIComponent(insight?.title || "")}&url=${encodeURIComponent(pageUrl)}`;

  const copyLink = async () => {
    try { await navigator.clipboard.writeText(pageUrl); toast.success("Link copiado."); }
    catch { toast.error("Não foi possível copiar."); }
  };

  return (
    <div className="mt-16 border-t border-black/10 pt-12" data-testid="insight-author">
      <div className="text-xs uppercase tracking-widest text-neutral-500 mb-5">Escrito por</div>
      <div className="grid md:grid-cols-12 gap-6 items-start">
        <div className="md:col-span-2">
          {author.photo ? (
            <img src={author.photo} alt={author.name} className="w-24 h-24 md:w-28 md:h-28 rounded-full object-cover" loading="lazy" />
          ) : (
            <div className="w-24 h-24 md:w-28 md:h-28 rounded-full bg-neutral-200 flex items-center justify-center text-2xl font-display text-neutral-500">{author.name?.split(" ").map((s) => s[0]).slice(0, 2).join("")}</div>
          )}
        </div>
        <div className="md:col-span-7">
          <div className="font-display text-2xl">{author.name || "—"}</div>
          {author.role && <div className="text-xs uppercase tracking-widest text-accent-orange mt-1">{author.role}</div>}
          {author.bio && <p className="text-sm text-neutral-700 leading-relaxed mt-3">{author.bio}</p>}
          {author.linkedin && (
            <a href={author.linkedin} target="_blank" rel="noopener noreferrer" data-testid="author-linkedin" className="inline-flex items-center gap-1.5 text-xs font-semibold mt-4 px-3 py-1.5 border border-black/15 rounded-full hover:bg-[#0a66c2] hover:text-white hover:border-transparent transition">
              <Linkedin className="w-3.5 h-3.5" /> Ver perfil no LinkedIn
            </a>
          )}
        </div>
        <div className="md:col-span-3 md:text-right">
          <div className="text-[10px] uppercase tracking-widest text-neutral-500 mb-2 md:mb-3 flex items-center md:justify-end gap-1.5"><Share2 className="w-3 h-3" /> Compartilhar</div>
          <div className="flex md:justify-end gap-2 flex-wrap">
            <a href={liShare} target="_blank" rel="noopener noreferrer" data-testid="share-linkedin" className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-2 bg-[#0a66c2] text-white rounded-full hover:opacity-90 transition">
              <Linkedin className="w-3.5 h-3.5" /> LinkedIn
            </a>
            <a href={twShare} target="_blank" rel="noopener noreferrer" data-testid="share-twitter" className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-2 border border-black/15 rounded-full hover:bg-black hover:text-white transition">
              <Twitter className="w-3.5 h-3.5" /> X
            </a>
            <button onClick={copyLink} data-testid="share-copy" className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-2 border border-black/15 rounded-full hover:bg-black hover:text-white transition">
              <Copy className="w-3.5 h-3.5" /> Copiar
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
