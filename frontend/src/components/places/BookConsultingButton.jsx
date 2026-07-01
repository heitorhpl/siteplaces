import React from "react";
import { Calendar } from "lucide-react";
import { useLang } from "@/lib/lang";
import { useContent } from "@/lib/content";

/**
 * Floating "Agendar Consultoria Grátis" CTA — mirrors the visual language of the Mordomo
 * Places button, but in accent-green so both float at the bottom without visual conflict.
 * Sits on the right; Mordomo sits centered. Opens WhatsApp with a pre-filled message.
 */
export default function BookConsultingButton() {
  const { t } = useLang();
  const { site: SITE = {} } = useContent();
  const C = t.cta || {};

  const label = C.consultancy || "Agendar Consultoria Grátis";
  const message = C.consultancyMessage || "Olá Places! Quero agendar uma consultoria gratuita para meu empreendimento.";
  const wa = SITE.whatsapp || "5562999999999";
  const href = `https://wa.me/${wa}?text=${encodeURIComponent(message)}`;

  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      data-testid="book-consulting-cta"
      aria-label={label}
      className="fixed bottom-6 right-6 z-40 bg-accent-green text-black rounded-full pl-3 pr-5 py-3 flex items-center gap-2 shadow-2xl border border-black/10 hover:bg-accent-yellow hover:text-black hover:scale-105 transition-all group"
    >
      <span className="relative flex h-2.5 w-2.5">
        <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-black/40 opacity-75"></span>
        <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-black"></span>
      </span>
      <Calendar className="w-4 h-4" />
      <span className="text-sm font-semibold hidden sm:inline uppercase tracking-wide">{label}</span>
    </a>
  );
}
