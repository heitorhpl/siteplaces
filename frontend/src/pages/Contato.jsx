import React, { useState, useEffect } from "react";
import axios from "axios";
import { useSearchParams } from "react-router-dom";
import Reveal from "@/components/places/Reveal";
import AnimatedBlob from "@/components/places/AnimatedBlob";
import SEO from "@/components/places/SEO";
import { useContent } from "@/lib/content";
import { useLang } from "@/lib/lang";
import { useLangKV } from "@/lib/useLangKV";
import { detectLocaleFromPath } from "@/lib/locales";
import { MessageCircle, Send, MapPin } from "lucide-react";

const maskPhone = (v) => {
  const d = v.replace(/\D/g, "").slice(0, 11);
  if (d.length <= 10) return d.replace(/^(\d{2})(\d{0,4})(\d{0,4}).*/, (_, a, b, c) => [a && `(${a})`, b && ` ${b}`, c && `-${c}`].filter(Boolean).join(""));
  return d.replace(/^(\d{2})(\d{1})(\d{4})(\d{0,4}).*/, "($1) $2 $3-$4");
};

export default function Contato() {
  const { site: SITE, services: SERVICES, presence_extended: PE_RAW = {} } = useContent();
  const CX = useLangKV("contact_extras") || {};
  const PE = PE_RAW || {};
  const { t } = useLang();
  // Prefer CMS-managed `presence_extended` (Onde estamos / Onde já fomos / Internacional).
  // Falls back to the static SITE.presence array if the KV is empty. Both shapes accept
  // string arrays like ["SP","MG","GO"].
  const presenceActive = (Array.isArray(PE.active) && PE.active.length ? PE.active : SITE.presence.active) || [];
  const presencePast = (Array.isArray(PE.past) && PE.past.length ? PE.past : SITE.presence.past) || [];
  const presenceIntl = (Array.isArray(PE.international) && PE.international.length ? PE.international : SITE.presence.international) || [];
  // Editable hero titles for the Contato page (CMS: contact_extras.hero / subhero / hero_success).
  const contactHeroTitle = CX.hero_title || t.pages?.contatoTitle || SITE.i18n?.[t?.lang]?.contact?.hero || "Venha tomar um café.";
  const contactHeroSubtitle = CX.hero_subtitle || t.pages?.contatoSubtitle || "Vamos tornar o seu produto imobiliário mais forte para o mercado?";
  const contactSuccessTitle = CX.success_title || "Te esperamos para um café.";
  const [sp] = useSearchParams();
  const [form, setForm] = useState({ name: "", email: "", phone: "", company: "", intent: sp.get("intent") === "partner" ? "Quero ser parceiro" : "Quero ser cliente", service: sp.get("service") || "", message: "", lgpd: false });
  const [errors, setErrors] = useState({});
  const [submitted, setSubmitted] = useState(false);

  // setForm is stable (React useState setter); only re-run when the search-params object changes.
  useEffect(() => { const s = sp.get("service"); if (s) setForm((f) => ({ ...f, service: s })); }, [sp]);

  const validate = () => {
    const e = {};
    if (!form.name) e.name = "Obrigatório";
    if (!form.email.includes("@")) e.email = "E-mail inválido";
    if (!form.phone || form.phone.replace(/\D/g, "").length < 10) e.phone = "Telefone inválido";
    if (!form.message) e.message = "Conte um pouco do seu projeto";
    if (!form.lgpd) e.lgpd = "Aceite necessário";
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const submit = async (ev) => {
    ev.preventDefault();
    if (!validate()) return;
    // Capture region + UTM context. `locale`/`market` are stamped from the URL prefix so a
    // visitor coming from /pt-pt/contacto is correctly tagged even without any client state.
    const currentLocale = (typeof window !== "undefined" ? detectLocaleFromPath(window.location.pathname) : null) || null;
    const utms = (() => {
      const u = {};
      if (typeof window !== "undefined") {
        const params = new URLSearchParams(window.location.search);
        ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term"].forEach((k) => { const v = params.get(k); if (v) u[k] = v; });
      }
      return u;
    })();
    const payload = {
      ...form,
      locale: currentLocale?.code || "pt-BR",
      market: currentLocale?.market || "BR",
      page_url: typeof window !== "undefined" ? window.location.href : "",
      landing_page: typeof document !== "undefined" ? (document.referrer || "") : "",
      ...utms,
      submitted_at: new Date().toISOString(),
    };
    // Persist to backend (fire-and-forget — WhatsApp is the primary conversion)
    try { await axios.post(`${process.env.REACT_APP_BACKEND_URL}/api/leads`, payload); } catch { /* ignore */ }
    const text = `Olá Places! Sou ${form.name} da ${form.company || "(empresa)"} . Interesse: ${form.intent}.${form.service ? ` Serviço: ${form.service}.` : ""} Mensagem: ${form.message}. Contato: ${form.email} / ${form.phone}. [${payload.locale}/${payload.market}]`;
    const url = `https://wa.me/${SITE.whatsapp}?text=${encodeURIComponent(text)}`;
    setSubmitted(true);
    window.open(url, "_blank");
  };

  return (
    <>
      <SEO
        title={t.pages?.contatoTitle || "Contato"}
        description="Fale com a Places. Unidades em Goiânia, Cuiabá e Brasília. Vamos tornar seu produto imobiliário mais forte para o mercado."
        focusKeyword="agência de marketing imobiliário contato"
        keywords={["contato Places", "agência imobiliária Goiânia", "marketing imobiliário Cuiabá", "marketing imobiliário Brasília"]}
        breadcrumbs={[
          { name: "Home", url: typeof window !== "undefined" ? window.location.origin + "/" : "/" },
          { name: "Contato", url: typeof window !== "undefined" ? window.location.href : "/contato" },
        ]}
      />
      <section className="theme-light pt-36 pb-16 md:pt-44 grain relative overflow-hidden">
        <AnimatedBlob className="bg-accent-orange top-10 right-0 w-[400px] h-[400px] opacity-30" />
        <div className="max-w-[1440px] mx-auto px-6 md:px-12 relative">
          <Reveal><div className="text-xs uppercase tracking-widest text-neutral-500 mb-4">{t.pages?.contatoEyebrow || "Contato"}</div><h1 className="font-display text-5xl md:text-7xl lg:text-8xl leading-[0.95]" data-testid="contact-hero-title">{contactHeroTitle}</h1><p className="mt-6 max-w-xl text-lg text-neutral-700" data-testid="contact-hero-subtitle">{contactHeroSubtitle}</p></Reveal>
        </div>
      </section>

      <section className="theme-light pb-16 pt-8 md:pt-0">
        <div className="max-w-[1440px] mx-auto px-6 md:px-12 grid md:grid-cols-2 gap-10">
          <Reveal>
            <div className="text-xs uppercase tracking-widest text-neutral-500 mb-4">Onde estamos</div>
            <div className="space-y-6">{SITE.units.map((u) => (<div key={u.city} className="flex gap-3 border-b border-black/10 pb-4"><MapPin className="w-5 h-5 text-accent-green flex-shrink-0 mt-1" /><div><div className="font-semibold">{u.city}/{u.state} {u.role !== "Unidade" && <span className="text-xs text-accent-orange">— {u.role}</span>}</div><div className="text-xs text-neutral-600 mt-1">{u.address}</div><div className="text-xs text-neutral-600">{u.phone}</div></div></div>))}</div>
            <div className="mt-8" data-testid="contact-presence"><div className="text-xs uppercase tracking-widest text-neutral-500 mb-3">Atuação</div><div className="text-sm" data-testid="contact-presence-past"><strong>Onde já fomos:</strong> {presencePast.join(", ")}</div><div className="text-sm mt-2" data-testid="contact-presence-international"><strong>Internacional:</strong> {presenceIntl.join(", ")}</div></div>
            <a href={`https://wa.me/${SITE.whatsapp}`} target="_blank" rel="noopener noreferrer" data-testid="contact-whatsapp-direct" className="mt-8 inline-flex items-center gap-2 bg-accent-green text-black btn-sharp rounded-full hover:bg-accent-yellow transition-colors"><MessageCircle className="w-4 h-4" /> WhatsApp direto</a>
          </Reveal>

          <Reveal delay={0.1}>
            <form onSubmit={submit} className="bg-white border border-black/10 p-6 md:p-8 space-y-4" data-testid="contact-form">
              {submitted && <div className="bg-accent-green/20 text-black text-sm p-3 mb-2">Abrindo o WhatsApp com sua mensagem...</div>}
              <div className="grid md:grid-cols-2 gap-4">
                <div><label className="text-xs text-neutral-500">Nome*</label><input value={form.name} onChange={(e) => setForm({...form, name: e.target.value})} data-testid="form-name" className={`w-full border ${errors.name?"border-red-500":"border-black/15"} px-3 py-2 rounded-md text-sm`} />{errors.name && <div className="text-xs text-red-500 mt-1">{errors.name}</div>}</div>
                <div><label className="text-xs text-neutral-500">E-mail*</label><input value={form.email} onChange={(e) => setForm({...form, email: e.target.value})} data-testid="form-email" className={`w-full border ${errors.email?"border-red-500":"border-black/15"} px-3 py-2 rounded-md text-sm`} />{errors.email && <div className="text-xs text-red-500 mt-1">{errors.email}</div>}</div>
                <div><label className="text-xs text-neutral-500">Telefone*</label><input value={form.phone} onChange={(e) => setForm({...form, phone: maskPhone(e.target.value)})} data-testid="form-phone" className={`w-full border ${errors.phone?"border-red-500":"border-black/15"} px-3 py-2 rounded-md text-sm`} />{errors.phone && <div className="text-xs text-red-500 mt-1">{errors.phone}</div>}</div>
                <div><label className="text-xs text-neutral-500">Empresa</label><input value={form.company} onChange={(e) => setForm({...form, company: e.target.value})} data-testid="form-company" className="w-full border border-black/15 px-3 py-2 rounded-md text-sm" /></div>
              </div>
              <div><label className="text-xs text-neutral-500">Interesse</label><select value={form.intent} onChange={(e) => setForm({...form, intent: e.target.value})} data-testid="form-intent" className="w-full border border-black/15 px-3 py-2 rounded-md text-sm bg-white"><option>Quero ser cliente</option><option>Quero ser parceiro</option><option>Quero trabalhar com vocês</option><option>Outro</option></select></div>
              <div><label className="text-xs text-neutral-500">Serviço de interesse</label><select value={form.service} onChange={(e) => setForm({...form, service: e.target.value})} data-testid="form-service" className="w-full border border-black/15 px-3 py-2 rounded-md text-sm bg-white"><option value="">Selecione</option>{SERVICES.map((s) => <option key={s.slug}>{s.title}</option>)}</select></div>
              <div><label className="text-xs text-neutral-500">Mensagem*</label><textarea value={form.message} onChange={(e) => setForm({...form, message: e.target.value})} rows={4} data-testid="form-message" className={`w-full border ${errors.message?"border-red-500":"border-black/15"} px-3 py-2 rounded-md text-sm`} />{errors.message && <div className="text-xs text-red-500 mt-1">{errors.message}</div>}</div>
              <label className="flex items-start gap-2 text-xs text-neutral-600"><input type="checkbox" checked={form.lgpd} onChange={(e) => setForm({...form, lgpd: e.target.checked})} data-testid="form-lgpd" /> <span>Garantimos a segurança dos seus dados de acordo com as premissas da LGPD.</span></label>
              {errors.lgpd && <div className="text-xs text-red-500">{errors.lgpd}</div>}
              <button type="submit" data-testid="form-submit" className="btn-sharp bg-black text-white rounded-full w-full justify-center hover:bg-accent-green hover:text-black"><Send className="w-4 h-4" /> Enviar via WhatsApp</button>
            </form>
          </Reveal>
        </div>
      </section>

      {/* MAP + FACADE — CMS editable */}
      {(CX.google_maps_embed || CX.facade_image_1 || CX.facade_image_2) && (
        <section className="theme-light py-16 md:py-24 border-t border-black/10" data-testid="contact-map-facade">
          <div className="max-w-[1440px] mx-auto px-6 md:px-12">
            <Reveal>
              <div className="text-xs uppercase tracking-widest text-neutral-500 mb-3">{t.sections?.ourHQ || "Nossa sede"}</div>
              <h2 className="font-display text-3xl md:text-5xl mb-10 leading-tight" data-testid="contact-success-title">{contactSuccessTitle}</h2>
            </Reveal>
            <div className="grid md:grid-cols-12 gap-4 md:gap-6">
              {CX.google_maps_embed && (
                <Reveal className="md:col-span-7">
                  <div className="aspect-[16/10] md:aspect-auto md:h-full overflow-hidden rounded-md border border-black/10 bg-neutral-200">
                    <iframe src={CX.google_maps_embed} title="Mapa da sede" loading="lazy" referrerPolicy="no-referrer-when-downgrade" allowFullScreen className="w-full h-full" data-testid="contact-map" />
                  </div>
                </Reveal>
              )}
              <div className="md:col-span-5 grid grid-cols-1 gap-4 md:gap-6">
                {CX.facade_image_1 && (
                  <Reveal delay={0.05}>
                    <figure className="overflow-hidden rounded-md group" data-testid="facade-image-1">
                      <div className="aspect-[16/10] overflow-hidden bg-neutral-200">
                        <img src={CX.facade_image_1} alt={CX.facade_caption_1 || "Fachada Places"} loading="lazy" className="w-full h-full object-cover group-hover:scale-105 transition duration-700" />
                      </div>
                      {CX.facade_caption_1 && <figcaption className="text-xs text-neutral-500 mt-2">{CX.facade_caption_1}</figcaption>}
                    </figure>
                  </Reveal>
                )}
                {CX.facade_image_2 && (
                  <Reveal delay={0.1}>
                    <figure className="overflow-hidden rounded-md group" data-testid="facade-image-2">
                      <div className="aspect-[16/10] overflow-hidden bg-neutral-200">
                        <img src={CX.facade_image_2} alt={CX.facade_caption_2 || "Fachada Places"} loading="lazy" className="w-full h-full object-cover group-hover:scale-105 transition duration-700" />
                      </div>
                      {CX.facade_caption_2 && <figcaption className="text-xs text-neutral-500 mt-2">{CX.facade_caption_2}</figcaption>}
                    </figure>
                  </Reveal>
                )}
              </div>
            </div>
          </div>
        </section>
      )}
    </>
  );
}
