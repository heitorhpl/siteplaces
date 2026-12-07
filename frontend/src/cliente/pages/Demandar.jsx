import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { toast } from "sonner";
import {
  Image, Calendar, Compass, Megaphone, Sparkles, Calculator, MessageCircle,
  AlertTriangle, Send, Loader2, ArrowLeft, CheckCircle2, Zap, Rocket, ExternalLink,
  GraduationCap,
} from "lucide-react";
import { clientApi } from "../lib/api";
import Field from "../components/Field";

const ICONS = {
  image: Image, calendar: Calendar, compass: Compass, megaphone: Megaphone,
  sparkles: Sparkles, calculator: Calculator, "message-circle": MessageCircle,
  "alert-triangle": AlertTriangle, zap: Zap, rocket: Rocket, "graduation-cap": GraduationCap,
};

const CORE_KEYS = ["piece_type", "description", "desired_deadline"];
const SEL = "mt-1 w-full bg-black/40 border border-white/12 rounded-lg px-3 py-2.5 text-sm text-white focus:border-accent-orange outline-none disabled:opacity-50";

/** Formulário de demanda específico por tipo — campos em lista de seleção. */
export default function Demandar() {
  const { kind } = useParams();
  const navigate = useNavigate();
  const [types, setTypes] = useState([]);
  const [products, setProducts] = useState([]);
  const [institutional, setInstitutional] = useState([]);
  const [form, setForm] = useState({});
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(null);

  useEffect(() => {
    Promise.all([
      clientApi.get("/demand-types"),
      clientApi.get("/hierarchy"),
    ]).then(([t, h]) => {
      setTypes(t.data.types || []);
      setProducts(h.data.products || []);
      setInstitutional(h.data.institutional_contracts || []);
    }).catch(() => {});
  }, []);

  const type = useMemo(() => types.find((t) => t.id === kind), [types, kind]);

  // Hierarquia manda na cascata: produto → contrato (ciclo) → campanha/projeto/ação.
  const contractOptions = useMemo(() => {
    if (!form.product_id) return institutional;
    return (products.find((p) => p.id === form.product_id)?.contracts) || [];
  }, [form.product_id, products, institutional]);

  const campaignOptions = useMemo(() => {
    const all = [...institutional, ...products.flatMap((p) => p.contracts || [])];
    if (form.contract_id) return all.find((c) => c.id === form.contract_id)?.campaigns || [];
    if (form.product_id) {
      const p = products.find((x) => x.id === form.product_id);
      return [...(p?.contracts || []).flatMap((c) => c.campaigns || []), ...(p?.campaigns_unlinked || [])];
    }
    return institutional.flatMap((c) => c.campaigns || []);
  }, [form.contract_id, form.product_id, products, institutional]);

  useEffect(() => { setForm({}); setSent(null); }, [kind]);

  const upd = useCallback((k, v) => setForm((s) => ({ ...s, [k]: v })), []);

  const submit = async () => {
    const missing = (type?.fields || []).filter((f) => { const v = form[f.key]; return f.required && (Array.isArray(v) ? !v.length : !v); });
    if (missing.length) return toast.error(`Falta preencher: ${missing.map((m) => m.label).join(", ")}`);
    setBusy(true);
    try {
      const custom = {};
      (type.fields || []).forEach((f) => {
        if (CORE_KEYS.includes(f.key)) return;
        const v = form[f.key];
        if (v && !(Array.isArray(v) && !v.length)) custom[f.label] = Array.isArray(v) ? v.join(" · ") : v;
      });
      const { data: created } = await clientApi.post("/demands", {
        kind: type.id,
        product_id: form.product_id || "",
        contract_id: form.contract_id || "",
        campaign_id: form.campaign_id || "",
        department: type.department,
        work_front: type.work_front,
        piece_type: form.piece_type || type.label,
        description: form.description || "",
        desired_deadline: form.desired_deadline || null,
        custom_fields: custom,
      });
      setSent(created || {});
      toast.success("Pedido registrado. A Places já recebeu.");
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Não consegui enviar o pedido.");
    }
    setBusy(false);
  };

  if (!type) {
    return <div className="h-64 rounded-2xl bg-white/[0.04] animate-pulse" data-testid="demandar-loading" />;
  }

  const Icon = ICONS[type.icon] || Send;

  if (sent) {
    return (
      <motion.div initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }}
        className="border border-emerald-400/40 bg-emerald-400/[0.07] rounded-2xl p-10 text-center" data-testid="demandar-sucesso">
        <CheckCircle2 className="w-12 h-12 text-emerald-400 mx-auto mb-4" />
        <h2 className="font-display text-2xl text-white">Pedido registrado</h2>
        <div className="text-xs uppercase tracking-widest text-emerald-400 mt-1">{type.label}</div>
        <p className="text-sm text-neutral-300 mt-2 max-w-md mx-auto">
          O pedido entrou na fila da Places e já aparece em Minhas Demandas, onde você acompanha o status.
        </p>
        {sent.clickup_task_url ? (
          <a href={sent.clickup_task_url} target="_blank" rel="noopener noreferrer" data-testid="demandar-clickup-link"
            className="inline-flex items-center gap-1.5 mt-3 text-[11px] font-bold text-accent-yellow">
            <ExternalLink className="w-3 h-3" /> tarefa aberta no ClickUp
          </a>
        ) : (
          <div className="text-[11px] text-neutral-500 mt-3" data-testid="demandar-clickup-pendente">
            {sent.clickup_status === "nao_configurado"
              ? "O ClickUp deste produto ainda não está conectado — a Places registra a tarefa manualmente."
              : "A tarefa está sendo aberta na operação da Places."}
          </div>
        )}
        <div className="flex flex-wrap gap-2 justify-center mt-5">
          <button onClick={() => navigate("/cliente/demandas")} data-testid="demandar-ver-demandas"
            className="text-xs font-bold bg-accent-orange text-black px-5 py-2.5 rounded-full">Ver minhas demandas</button>
          <button onClick={() => { setForm({}); setSent(null); }}
            className="text-xs font-bold border border-white/20 text-white px-5 py-2.5 rounded-full">Fazer outro pedido</button>
        </div>
      </motion.div>
    );
  }

  return (
    <div className="space-y-5" data-testid={`demandar-${type.id}`}>
      <header>
        <button onClick={() => navigate("/cliente/demandas")}
          className="text-[10px] uppercase tracking-widest text-neutral-500 hover:text-accent-orange flex items-center gap-1 mb-2">
          <ArrowLeft className="w-3 h-3" /> minhas demandas
        </button>
        <div className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-xl bg-accent-orange/10 border border-accent-orange/30 grid place-items-center shrink-0">
            <Icon className="w-5 h-5 text-accent-orange" />
          </div>
          <div>
            <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight text-white">{type.label}</h1>
            <p className="text-xs sm:text-sm text-neutral-400 mt-0.5 max-w-3xl">{type.intro}</p>
          </div>
        </div>
      </header>

      <section className="border border-white/10 rounded-2xl bg-[#121212] p-5 space-y-4" data-testid="demandar-form">
        <div className="grid sm:grid-cols-3 gap-3">
          <label className="block">
            <span className="text-[10px] uppercase tracking-widest font-semibold text-neutral-500">Produto</span>
            <select value={form.product_id || ""} onChange={(e) => { upd("product_id", e.target.value); upd("contract_id", ""); upd("campaign_id", ""); }}
              data-testid="demandar-produto" className={SEL}>
              <option value="">— institucional / sem produto —</option>
              {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="text-[10px] uppercase tracking-widest font-semibold text-neutral-500">Contrato / ciclo</span>
            <select value={form.contract_id || ""} onChange={(e) => { upd("contract_id", e.target.value); upd("campaign_id", ""); }}
              data-testid="demandar-contrato" className={SEL}>
              <option value="">— sem contrato específico —</option>
              {contractOptions.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.cycle}{c.number ? ` · ${c.number}` : ""}{c.status !== "Ativo" ? ` (${c.status})` : ""}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="text-[10px] uppercase tracking-widest font-semibold text-neutral-500">Campanha / projeto / ação</span>
            <select value={form.campaign_id || ""} onChange={(e) => upd("campaign_id", e.target.value)}
              data-testid="demandar-campanha" className={SEL} disabled={!campaignOptions.length}>
              <option value="">{campaignOptions.length ? "— sem campanha —" : "— nenhuma no contrato —"}</option>
              {campaignOptions.map((c) => <option key={c.id} value={c.id}>{c.kind}: {c.name}</option>)}
            </select>
          </label>
        </div>

        <div className="grid sm:grid-cols-2 gap-3">
          {(type.fields || []).map((f) => (
            <div key={f.key} className={f.type === "textarea" ? "sm:col-span-2" : ""}>
              <Field field={f} value={form[f.key]} onChange={(v) => upd(f.key, v)} testid={`demandar-campo-${f.key}`} />
            </div>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-3 pt-2">
          <button onClick={submit} disabled={busy} data-testid="demandar-enviar"
            className="text-sm font-bold bg-gradient-to-r from-accent-orange to-accent-yellow text-black px-6 py-3 rounded-full flex items-center gap-2 disabled:opacity-50">
            {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />} Enviar pedido
          </button>
          <span className="text-[11px] text-neutral-500">
            Vai para a frente de <strong className="text-neutral-300">{type.work_front}</strong> · departamento {type.department}
          </span>
        </div>
      </section>
    </div>
  );
}
