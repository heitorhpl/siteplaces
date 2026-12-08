import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { toast } from "sonner";
import {
  Bell, BellOff, CheckCheck, Mail, RefreshCw, Loader2, ArrowUpRight, ShieldAlert, Info,
  TrendingUp, CircleCheck,
} from "lucide-react";
import { clientApi } from "../lib/api";

const SEV = {
  critico: { tone: "border-rose-500/50 bg-rose-500/5", icon: ShieldAlert, color: "text-rose-400", label: "crítico" },
  atencao: { tone: "border-accent-yellow/50 bg-accent-yellow/5", icon: Bell, color: "text-accent-yellow", label: "atenção" },
  boa_noticia: { tone: "border-emerald-500/40 bg-emerald-500/5", icon: TrendingUp, color: "text-emerald-400", label: "boa notícia" },
  info: { tone: "border-white/12", icon: Info, color: "text-neutral-400", label: "informação" },
};

const when = (iso) => {
  const d = new Date(iso);
  return isNaN(d) ? "" : d.toLocaleString("pt-BR", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
};

/** Central de alertas: o que mudou, por que importa e onde decidir. */
export default function Alertas() {
  const [data, setData] = useState(null);
  const [prefs, setPrefs] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    clientApi.get("/notifications").then(({ data }) => setData(data)).catch(() => setData({ items: [] }));
    clientApi.get("/notifications/prefs").then(({ data }) => setPrefs(data)).catch(() => {});
  }, []);
  useEffect(() => { load(); }, [load]);

  const refresh = async () => {
    setBusy(true);
    try {
      const { data: r } = await clientApi.post("/notifications/refresh", {});
      toast.success(r.novos ? `${r.novos} alerta(s) novo(s).` : "Nenhum alerta novo — tudo sob controle.");
      load();
      window.dispatchEvent(new Event("places:notifications-changed"));
    } catch {
      toast.error("Não consegui atualizar os alertas.");
    }
    setBusy(false);
  };

  const readAll = async () => {
    await clientApi.post("/notifications/read-all");
    load();
    window.dispatchEvent(new Event("places:notifications-changed"));
  };

  const read = async (id) => {
    await clientApi.post(`/notifications/${id}/read`);
    load();
    window.dispatchEvent(new Event("places:notifications-changed"));
  };

  const savePrefs = async (next) => {
    setPrefs({ ...prefs, ...next });
    await clientApi.put("/notifications/prefs", {
      email: next.email ?? prefs.email,
      email_categories: next.email_categories ?? prefs.email_categories,
      muted_categories: next.muted_categories ?? prefs.muted_categories,
    });
    toast.success("Preferências salvas.");
  };

  const toggle = (list, key) => (list || []).includes(key) ? list.filter((k) => k !== key) : [...(list || []), key];

  return (
    <div className="space-y-6" data-testid="cliente-alertas">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-accent-orange flex items-center gap-1.5">
            <Bell className="w-3 h-3" /> Central de alertas
          </div>
          <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight">O que mudou na sua operação</h1>
          <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl">
            Alerta só nasce de fato observado nos seus dados — e leva direto para a página onde a decisão acontece.
          </p>
        </div>
        <div className="flex gap-1.5">
          <button onClick={refresh} disabled={busy} data-testid="alertas-atualizar"
            className="text-[11px] font-bold border border-white/15 hover:border-accent-orange text-neutral-200 px-4 py-2.5 rounded-full flex items-center gap-1.5">
            {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />} Verificar agora
          </button>
          <button onClick={readAll} data-testid="alertas-marcar-lidos"
            className="text-[11px] font-bold border border-white/15 hover:border-white/40 text-neutral-300 px-4 py-2.5 rounded-full flex items-center gap-1.5">
            <CheckCheck className="w-3.5 h-3.5" /> Marcar tudo como lido
          </button>
        </div>
      </header>

      {!data && <div className="space-y-2">{[0, 1, 2].map((i) => <div key={i} className="h-20 rounded-2xl bg-white/[0.04] animate-pulse" />)}</div>}

      {data?.items?.length === 0 && (
        <div className="rounded-3xl border border-dashed border-white/15 p-8 text-center" data-testid="alertas-vazio">
          <CircleCheck className="w-8 h-8 mx-auto text-emerald-500/60" />
          <div className="font-display text-lg mt-2">Nenhum alerta aberto</div>
          <p className="text-xs text-neutral-500 mt-1">A varredura roda toda semana e sempre que novos dados entram na base.</p>
        </div>
      )}

      <div className="space-y-2">
        {(data?.items || []).map((n, i) => {
          const s = SEV[n.severity] || SEV.info;
          return (
            <motion.div key={n.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.03 }}
              data-testid={`alerta-${n.id}`}
              className={`rounded-2xl border p-4 flex flex-wrap items-start gap-3 ${s.tone} ${n.read ? "opacity-55" : ""}`}>
              <s.icon className={`w-4 h-4 mt-0.5 shrink-0 ${s.color}`} />
              <div className="flex-1 min-w-[220px]">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[9px] uppercase tracking-widest text-neutral-500">{data.categories?.[n.category] || n.category}</span>
                  <span className="text-[9px] uppercase tracking-widest text-neutral-600">{when(n.created_at)}</span>
                  {!n.read && <span className="w-1.5 h-1.5 rounded-full bg-accent-orange" />}
                </div>
                <div className="text-sm text-white mt-1 leading-snug">{n.title}</div>
                <div className="text-[11px] text-neutral-400 mt-0.5 leading-snug">{n.body}</div>
              </div>
              <div className="flex items-center gap-1.5">
                <Link to={n.link || "/cliente"} onClick={() => read(n.id)} data-testid={`alerta-${n.id}-abrir`}
                  className="text-[10px] uppercase tracking-widest font-bold text-black bg-accent-orange px-3.5 py-1.5 rounded-full flex items-center gap-1">
                  {n.cta || "Abrir"} <ArrowUpRight className="w-3 h-3" />
                </Link>
                {!n.read && (
                  <button onClick={() => read(n.id)} data-testid={`alerta-${n.id}-lido`}
                    className="text-[10px] uppercase tracking-widest border border-white/15 text-neutral-400 px-3 py-1.5 rounded-full">
                    lido
                  </button>
                )}
              </div>
            </motion.div>
          );
        })}
      </div>

      {prefs && (
        <section className="rounded-2xl border border-white/10 bg-[#121212] p-5" data-testid="alertas-preferencias">
          <div className="text-xs uppercase tracking-[0.18em] font-bold text-neutral-300 mb-1">Como você quer ser avisado</div>
          <p className="text-[11px] text-neutral-500 mb-3">Alerta demais vira ruído: escolha o que vale um e-mail e o que você prefere silenciar.</p>

          <button onClick={() => savePrefs({ email: !prefs.email })} data-testid="alertas-toggle-email"
            className={`text-[11px] font-bold px-4 py-2 rounded-full border flex items-center gap-1.5 mb-4 ${
              prefs.email ? "border-accent-orange text-accent-orange" : "border-white/15 text-neutral-400"}`}>
            {prefs.email ? <Mail className="w-3.5 h-3.5" /> : <BellOff className="w-3.5 h-3.5" />}
            {prefs.email ? "Recebendo e-mail dos temas marcados" : "E-mail desligado — só avisos na plataforma"}
          </button>

          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <div className="text-[9px] uppercase tracking-[0.16em] text-neutral-500 mb-1.5">Avisar também por e-mail</div>
              <div className="flex flex-wrap gap-1.5">
                {Object.entries(prefs.categories || {}).map(([k, label]) => (
                  <button key={k} disabled={!prefs.email} data-testid={`alertas-email-${k}`}
                    onClick={() => savePrefs({ email_categories: toggle(prefs.email_categories, k) })}
                    className={`text-[10px] px-3 py-1.5 rounded-full border transition-colors disabled:opacity-30 ${
                      (prefs.email_categories || []).includes(k) ? "border-accent-orange text-accent-orange" : "border-white/12 text-neutral-400"}`}>
                    {label}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <div className="text-[9px] uppercase tracking-[0.16em] text-neutral-500 mb-1.5">Silenciar na plataforma</div>
              <div className="flex flex-wrap gap-1.5">
                {Object.entries(prefs.categories || {}).map(([k, label]) => (
                  <button key={k} data-testid={`alertas-mudo-${k}`}
                    onClick={() => savePrefs({ muted_categories: toggle(prefs.muted_categories, k) })}
                    className={`text-[10px] px-3 py-1.5 rounded-full border transition-colors ${
                      (prefs.muted_categories || []).includes(k) ? "border-rose-400/60 text-rose-300" : "border-white/12 text-neutral-400"}`}>
                    {label}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
