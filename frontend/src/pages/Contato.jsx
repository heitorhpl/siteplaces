import React, { useState, useEffect } from "react";
import { useSearchParams } from "react-router-dom";
import Reveal from "@/components/places/Reveal";
import AnimatedBlob from "@/components/places/AnimatedBlob";
import SEO from "@/components/places/SEO";
import { useContent } from "@/lib/content";
import { useLang } from "@/lib/lang";
import { MessageCircle, Send, MapPin } from "lucide-react";
import Timeline38 from "@/components/places/Timeline38";

const maskPhone = (v) => {
  const d = v.replace(/\D/g, "").slice(0, 11);
  if (d.length <= 10) return d.replace(/^(\d{2})(\d{0,4})(\d{0,4}).*/, (_, a, b, c) => [a && `(${a})`, b && ` ${b}`, c && `-${c}`].filter(Boolean).join(""));
  return d.replace(/^(\d{2})(\d{1})(\d{4})(\d{0,4}).*/, "($1) $2 $3-$4");
};

export default function Contato() {
  const { site: SITE, services: SERVICES, contact_extras: CX = {} } = useContent();
  const { t } = useLang();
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

  const submit = (ev) => {
    ev.preventDefault();
    if (!validate()) return;
    const text = `Olá Places! Sou ${form.name} da ${form.company || "(empresa)"} . Interesse: ${form.intent}.${form.service ? ` Serviço: ${form.service}.` : ""} Mensagem: ${form.message}. Contato: ${form.email} / ${form.phone}.`;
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
          <Reveal><div className="text-xs uppercase tracking-widest text-neutral-500 mb-4">{t.pages?.contatoEyebrow || "Contato"}</div><h1 className="font-display text-5xl md:text-7xl lg:text-8xl leading-[0.95]">{t.pages?.contatoTitle || "Venha tomar um café."}</h1><p className="mt-6 max-w-xl text-lg text-neutral-700">{t.pages?.contatoSubtitle || "Vamos tornar o seu produto imobiliário mais forte para o mercado?"}</p></Reveal>
        </div>
      </section>

      <section className="theme-light pb-16">
        <div className="max-w-[1440px] mx-auto px-6 md:px-12 grid md:grid-cols-2 gap-10">
          <Reveal>
            <div className="text-xs uppercase tracking-widest text-neutral-500 mb-4">Onde estamos</div>
            <div className="space-y-6">{SITE.units.map((u) => (<div key={u.city} className="flex gap-3 border-b border-black/10 pb-4"><MapPin className="w-5 h-5 text-accent-green flex-shrink-0 mt-1" /><div><div className="font-semibold">{u.city}/{u.state} {u.role !== "Unidade" && <span className="text-xs text-accent-orange">— {u.role}</span>}</div><div className="text-xs text-neutral-600 mt-1">{u.address}</div><div className="text-xs text-neutral-600">{u.phone}</div></div></div>))}</div>
            <div className="mt-8"><div className="text-xs uppercase tracking-widest text-neutral-500 mb-3">Atuação</div><div className="text-sm"><strong>Onde já fomos:</strong> {SITE.presence.past.join(", ")}</div><div className="text-sm mt-2"><strong>Internacional:</strong> {SITE.presence.international.join(", ")}</div></div>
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
              <h2 className="font-display text-3xl md:text-5xl mb-10 leading-tight">{t.sections?.ourHQHeadline || "Te esperamos para um café."}</h2>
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
      <Timeline38 />
    </>
  );
}
