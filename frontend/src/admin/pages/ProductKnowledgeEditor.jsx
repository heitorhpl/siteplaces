import React, { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import {
  BrainCircuit, Loader2, Save, Sparkles, Users, Megaphone, Library, FileText,
  ShieldCheck, Plus, Trash2, History, CheckCircle2,
} from "lucide-react";
import { api } from "../lib/api";

const TABS = [
  { id: "dna", label: "DNA do Produto", icon: BrainCircuit },
  { id: "vision", label: "Visão Estratégica Places", icon: Sparkles },
  { id: "personas", label: "Personas", icon: Users },
  { id: "campaign", label: "Briefing de Campanha", icon: Megaphone },
  { id: "global", label: "Inteligência Global", icon: Library },
];

const field = "w-full bg-black/40 border border-white/12 rounded-lg px-3 py-2 text-sm text-white focus:border-accent-orange outline-none";
const lbl = "text-[10px] uppercase tracking-[0.14em] text-neutral-500 mb-1 block";

/** Central de conhecimento do empreendimento: o que a IA sabe antes de analisar. */
export default function ProductKnowledgeEditor() {
  const [tab, setTab] = useState("dna");
  const [clients, setClients] = useState([]);
  const [clientId, setClientId] = useState("");
  const [products, setProducts] = useState([]);
  const [productId, setProductId] = useState("");
  const [campaigns, setCampaigns] = useState([]);
  const [campaignId, setCampaignId] = useState("");
  const [schema, setSchema] = useState(null);
  const [data, setData] = useState(null);
  const [dna, setDna] = useState({ values: {}, sources: {}, validated: [] });
  const [vision, setVision] = useState({ blocks: {}, free_text: "", visibility: "interno", ai_allowed: true });
  const [brief, setBrief] = useState({});
  const [globalItems, setGlobalItems] = useState([]);
  const [newGlobal, setNewGlobal] = useState({ title: "", kind: "Metodologia", content: "" });
  const [persona, setPersona] = useState({ name: "", kind: "planejada", profile: "", motivations: "", objections: "", media_habits: "" });
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/admin/clients-auth").then(({ data }) => setClients((data || []).filter((c) => !c.parent_client_id))).catch(() => {});
    api.get("/admin/knowledge/schema").then(({ data }) => setSchema(data)).catch(() => {});
    api.get("/admin/knowledge/global").then(({ data }) => setGlobalItems(data.items || [])).catch(() => {});
  }, []);

  useEffect(() => {
    setProductId(""); setCampaignId("");
    if (!clientId) return setProducts([]);
    api.get("/admin/client-products", { params: { client_id: clientId } }).then(({ data }) => setProducts(data || []));
    api.get("/admin/client-campaigns", { params: { client_id: clientId } }).then(({ data }) => setCampaigns(data || [])).catch(() => setCampaigns([]));
  }, [clientId]);

  const load = useCallback(() => {
    if (!productId) { setData(null); return; }
    api.get(`/admin/knowledge/product/${productId}`).then(({ data }) => {
      setData(data);
      setDna({ values: data.dna?.values || {}, sources: data.dna?.sources || {}, validated: data.dna?.validated || [] });
      setVision({
        blocks: data.vision?.blocks || {}, free_text: data.vision?.free_text || "",
        visibility: data.vision?.visibility || "interno", ai_allowed: data.vision?.ai_allowed !== false,
      });
    });
  }, [productId]);
  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    if (!campaignId) return setBrief({});
    api.get(`/admin/knowledge/campaign/${campaignId}`).then(({ data }) => setBrief(data || {}));
  }, [campaignId]);

  const saveDna = async () => {
    setBusy(true);
    try {
      await api.put(`/admin/knowledge/product/${productId}/dna`, dna);
      toast.success("DNA salvo — nova versão registrada.");
      load();
    } catch { toast.error("Não consegui salvar o DNA."); }
    setBusy(false);
  };

  const saveVision = async () => {
    setBusy(true);
    try {
      await api.put(`/admin/knowledge/product/${productId}/vision`, vision);
      toast.success("Visão estratégica salva — nova versão registrada.");
      load();
    } catch { toast.error("Não consegui salvar a visão."); }
    setBusy(false);
  };

  const extract = async () => {
    setBusy(true);
    try {
      const { data: r } = await api.post(`/admin/knowledge/product/${productId}/extract`);
      if (r.aviso) toast.warning(r.aviso);
      const found = Object.keys(r.values || {}).length;
      if (found) {
        setDna((d) => ({
          values: { ...d.values, ...r.values },
          sources: { ...d.sources, ...Object.fromEntries(Object.keys(r.values).map((k) => [k, "extraido"])) },
          validated: d.validated,
        }));
        toast.success(`${found} campo(s) sugerido(s) de ${r.documentos} documento(s). Revise e salve.`);
      } else if (!r.aviso) toast.info("Nenhuma informação explícita encontrada nos documentos.");
      if ((r.conflitos || []).length) toast.warning(`Conflitos: ${r.conflitos.join(" · ")}`, { duration: 12000 });
    } catch { toast.error("A leitura dos documentos falhou."); }
    setBusy(false);
  };

  const addPersona = async () => {
    if (!persona.name) return toast.error("Dê um nome à persona.");
    await api.post("/admin/knowledge/personas", { ...persona, product_id: productId });
    setPersona({ name: "", kind: "planejada", profile: "", motivations: "", objections: "", media_habits: "" });
    toast.success("Persona cadastrada.");
    load();
  };

  const delPersona = async (id) => { await api.delete(`/admin/knowledge/personas/${id}`); load(); };

  const saveBrief = async () => {
    await api.put(`/admin/knowledge/campaign/${campaignId}`, brief);
    toast.success("Briefing da campanha salvo.");
  };

  const addGlobal = async () => {
    if (!newGlobal.title || !newGlobal.content) return toast.error("Título e conteúdo são obrigatórios.");
    await api.post("/admin/knowledge/global", newGlobal);
    setNewGlobal({ title: "", kind: "Metodologia", content: "" });
    const { data } = await api.get("/admin/knowledge/global");
    setGlobalItems(data.items || []);
    toast.success("Conhecimento global adicionado.");
  };

  const delGlobal = async (id) => {
    await api.delete(`/admin/knowledge/global/${id}`);
    setGlobalItems((g) => g.filter((x) => x.id !== id));
  };

  const setVal = (k, v) => setDna((d) => ({ ...d, values: { ...d.values, [k]: v }, sources: { ...d.sources, [k]: d.sources[k] || "places" } }));
  const toggleMulti = (k, opt) => {
    const cur = Array.isArray(dna.values[k]) ? dna.values[k] : (dna.values[k] ? [dna.values[k]] : []);
    setVal(k, cur.includes(opt) ? cur.filter((o) => o !== opt) : [...cur, opt]);
  };
  const toggleValidated = (k) => setDna((d) => ({
    ...d, validated: d.validated.includes(k) ? d.validated.filter((x) => x !== k) : [...d.validated, k],
  }));

  return (
    <div className="space-y-5" data-testid="admin-product-knowledge">
      <header>
        <h1 className="font-display text-2xl tracking-tight flex items-center gap-2">
          <BrainCircuit className="w-5 h-5 text-accent-orange" /> Central de Inteligência do Produto
        </h1>
        <p className="text-xs text-neutral-400 mt-1 max-w-3xl">
          Tudo o que é cadastrado aqui alimenta o motor de insights do Funil &amp; Dashboards, o fechamento mensal e as
          recomendações. Fato, diretriz e hipótese ficam separados — a IA confronta a estratégia com a evidência.
        </p>
      </header>

      <div className="grid sm:grid-cols-3 gap-2">
        <div>
          <span className={lbl}>Cliente</span>
          <select value={clientId} onChange={(e) => setClientId(e.target.value)} className={field} data-testid="knowledge-client-select">
            <option value="">Selecione…</option>
            {clients.map((c) => <option key={c.id} value={c.id}>{c.company || c.name || c.email}</option>)}
          </select>
        </div>
        <div>
          <span className={lbl}>Produto / empreendimento</span>
          <select value={productId} onChange={(e) => setProductId(e.target.value)} className={field} disabled={!clientId} data-testid="knowledge-product-select">
            <option value="">Selecione…</option>
            {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </div>
        <div>
          <span className={lbl}>Campanha (para o briefing)</span>
          <select value={campaignId} onChange={(e) => setCampaignId(e.target.value)} className={field} disabled={!clientId} data-testid="knowledge-campaign-select">
            <option value="">Selecione…</option>
            {campaigns.filter((c) => !productId || c.product_id === productId).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </div>
      </div>

      <div className="flex flex-wrap gap-1.5 border-b border-white/8 pb-2">
        {TABS.map((t) => (
          <button key={t.id} onClick={() => setTab(t.id)} data-testid={`knowledge-tab-${t.id}`}
            className={`text-[11px] font-semibold px-3.5 py-2 rounded-full flex items-center gap-1.5 transition-colors ${
              tab === t.id ? "bg-accent-orange text-black" : "text-neutral-400 hover:text-white"}`}>
            <t.icon className="w-3.5 h-3.5" /> {t.label}
          </button>
        ))}
      </div>

      {tab !== "global" && !productId && (
        <div className="text-xs text-neutral-500 border border-dashed border-white/15 rounded-xl p-6 text-center" data-testid="knowledge-sem-produto">
          Escolha cliente e produto para editar o conhecimento do empreendimento.
        </div>
      )}

      {tab === "dna" && productId && schema && (
        <section className="space-y-4" data-testid="knowledge-dna">
          <div className="flex flex-wrap items-center gap-2">
            <button onClick={extract} disabled={busy} data-testid="knowledge-extract"
              className="text-[11px] font-bold border border-white/15 hover:border-accent-orange text-neutral-200 px-4 py-2 rounded-full flex items-center gap-1.5">
              {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <FileText className="w-3.5 h-3.5" />}
              Ler book e documentos para sugerir campos
            </button>
            <span className="text-[10px] text-neutral-500">
              {data?.book_files?.length || 0} arquivo(s) no repositório · {data?.intel_docs?.length || 0} PDF(s) no pool de inteligência
              {data?.dna?.version ? ` · versão atual ${data.dna.version}` : ""}
            </span>
          </div>

          <div className="grid lg:grid-cols-2 gap-3">
            {schema.dna_fields.map((f) => {
              const val = dna.values[f.key];
              const arr = Array.isArray(val) ? val : val ? [val] : [];
              return (
                <div key={f.key} className="border border-white/10 rounded-xl p-3.5 bg-[#121212]" data-testid={`dna-field-${f.key}`}>
                  <div className="flex items-start justify-between gap-2 mb-1.5">
                    <span className="text-xs text-neutral-200">{f.label}</span>
                    <span className={`text-[9px] uppercase tracking-widest px-2 py-0.5 rounded-full border ${
                      f.nature === "factual" ? "border-sky-400/40 text-sky-300" : "border-accent-yellow/40 text-accent-yellow"}`}>
                      {f.nature === "factual" ? "fato" : "diretriz"}
                    </span>
                  </div>

                  {f.type === "text" && (
                    <textarea value={val || ""} onChange={(e) => setVal(f.key, e.target.value)} rows={2} className={field} />
                  )}
                  {f.type === "select" && (
                    <select value={val || ""} onChange={(e) => setVal(f.key, e.target.value)} className={field}>
                      <option value="">—</option>
                      {f.options.map((o) => <option key={o} value={o}>{o}</option>)}
                    </select>
                  )}
                  {f.type === "multi" && (
                    <div className="flex flex-wrap gap-1">
                      {f.options.map((o) => (
                        <button key={o} onClick={() => toggleMulti(f.key, o)}
                          className={`text-[10px] px-2.5 py-1 rounded-full border transition-colors ${
                            arr.includes(o) ? "border-accent-orange text-accent-orange" : "border-white/12 text-neutral-400"}`}>
                          {o}
                        </button>
                      ))}
                    </div>
                  )}

                  <div className="flex items-center gap-2 mt-2">
                    <span className="text-[9px] text-neutral-600">
                      procedência: {dna.sources[f.key] === "extraido" ? "extraído de documento" : dna.sources[f.key] === "cliente" ? "informado pelo cliente" : "Places"}
                    </span>
                    <button onClick={() => toggleValidated(f.key)} data-testid={`dna-validar-${f.key}`}
                      className={`ml-auto text-[9px] uppercase tracking-widest flex items-center gap-1 ${
                        dna.validated.includes(f.key) ? "text-emerald-400" : "text-neutral-600"}`}>
                      <CheckCircle2 className="w-3 h-3" /> validado
                    </button>
                  </div>
                </div>
              );
            })}
          </div>

          <button onClick={saveDna} disabled={busy} data-testid="knowledge-save-dna"
            className="bg-accent-orange text-black font-bold text-xs px-6 py-3 rounded-full flex items-center gap-2">
            <Save className="w-4 h-4" /> Salvar DNA do produto
          </button>
        </section>
      )}

      {tab === "vision" && productId && schema && (
        <section className="space-y-3" data-testid="knowledge-vision">
          <div className="flex flex-wrap items-center gap-2">
            <div>
              <span className={lbl}>Visibilidade</span>
              <select value={vision.visibility} onChange={(e) => setVision((v) => ({ ...v, visibility: e.target.value }))}
                className={field} data-testid="vision-visibility">
                {schema.visibility.map((v) => <option key={v} value={v}>{schema.visibility_labels[v]}</option>)}
              </select>
            </div>
            <button onClick={() => setVision((v) => ({ ...v, ai_allowed: !v.ai_allowed }))} data-testid="vision-ai-toggle"
              className={`mt-4 text-[11px] font-bold px-4 py-2 rounded-full border flex items-center gap-1.5 ${
                vision.ai_allowed ? "border-emerald-400/50 text-emerald-300" : "border-white/15 text-neutral-500"}`}>
              <ShieldCheck className="w-3.5 h-3.5" /> {vision.ai_allowed ? "A IA pode usar como contexto" : "Fora do alcance da IA"}
            </button>
            <span className="text-[10px] text-neutral-500 mt-4 max-w-md">
              Autorizar o uso pela IA não autoriza reproduzir o conteúdo ao cliente: material interno sustenta a análise sem aparecer no portal.
            </span>
          </div>

          <div className="grid lg:grid-cols-2 gap-3">
            {schema.vision_blocks.map((b) => (
              <div key={b.key} data-testid={`vision-block-${b.key}`}>
                <span className={lbl}>{b.label}</span>
                <textarea rows={3} className={field} value={vision.blocks[b.key] || ""}
                  onChange={(e) => setVision((v) => ({ ...v, blocks: { ...v.blocks, [b.key]: e.target.value } }))} />
              </div>
            ))}
          </div>

          <div>
            <span className={lbl}>Texto livre — sua leitura, sem formulário</span>
            <textarea rows={10} className={field} value={vision.free_text} data-testid="vision-free-text"
              onChange={(e) => setVision((v) => ({ ...v, free_text: e.target.value }))}
              placeholder="Escreva como pensa: o contexto do produto, o que considera relevante, públicos, riscos, percepções a construir…" />
          </div>

          <button onClick={saveVision} disabled={busy} data-testid="knowledge-save-vision"
            className="bg-accent-orange text-black font-bold text-xs px-6 py-3 rounded-full flex items-center gap-2">
            <Save className="w-4 h-4" /> Salvar visão estratégica
          </button>
        </section>
      )}

      {tab === "personas" && productId && schema && (
        <section className="space-y-4" data-testid="knowledge-personas">
          <div className="grid lg:grid-cols-2 gap-3">
            {(data?.personas || []).map((p) => (
              <div key={p.id} className="border border-white/10 rounded-xl p-4 bg-[#121212]" data-testid={`persona-${p.id}`}>
                <div className="flex items-center gap-2">
                  <span className="text-sm text-white">{p.name}</span>
                  <span className="text-[9px] uppercase tracking-widest border border-white/12 rounded-full px-2 py-0.5 text-neutral-400">
                    {schema.persona_kinds[p.kind] || p.kind}
                  </span>
                  <button onClick={() => delPersona(p.id)} data-testid={`persona-${p.id}-delete`} className="ml-auto text-neutral-600 hover:text-rose-400">
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
                <p className="text-[11px] text-neutral-400 mt-1.5 leading-snug">{p.profile}</p>
                {p.objections && <p className="text-[10px] text-neutral-500 mt-1">Objeções: {p.objections}</p>}
              </div>
            ))}
          </div>

          <div className="border border-white/10 rounded-xl p-4 space-y-2">
            <div className="text-xs uppercase tracking-widest text-neutral-400">Nova persona</div>
            <div className="grid sm:grid-cols-2 gap-2">
              <input className={field} placeholder="Nome da persona" value={persona.name} data-testid="persona-name"
                onChange={(e) => setPersona({ ...persona, name: e.target.value })} />
              <select className={field} value={persona.kind} data-testid="persona-kind"
                onChange={(e) => setPersona({ ...persona, kind: e.target.value })}>
                {Object.entries(schema.persona_kinds).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </div>
            <textarea className={field} rows={2} placeholder="Perfil: demografia, renda, composição familiar, região" value={persona.profile}
              onChange={(e) => setPersona({ ...persona, profile: e.target.value })} data-testid="persona-profile" />
            <div className="grid sm:grid-cols-3 gap-2">
              <input className={field} placeholder="Motivações" value={persona.motivations} onChange={(e) => setPersona({ ...persona, motivations: e.target.value })} />
              <input className={field} placeholder="Objeções" value={persona.objections} onChange={(e) => setPersona({ ...persona, objections: e.target.value })} />
              <input className={field} placeholder="Hábitos de mídia" value={persona.media_habits} onChange={(e) => setPersona({ ...persona, media_habits: e.target.value })} />
            </div>
            <button onClick={addPersona} data-testid="persona-add"
              className="bg-accent-orange text-black font-bold text-xs px-5 py-2.5 rounded-full flex items-center gap-1.5">
              <Plus className="w-3.5 h-3.5" /> Adicionar persona
            </button>
          </div>
        </section>
      )}

      {tab === "campaign" && (
        <section className="space-y-3" data-testid="knowledge-campaign">
          {!campaignId ? (
            <div className="text-xs text-neutral-500 border border-dashed border-white/15 rounded-xl p-6 text-center">
              Escolha a campanha para registrar o briefing estratégico do período.
            </div>
          ) : (
            <>
              <div className="grid lg:grid-cols-2 gap-3">
                {[["briefing", "Briefing da campanha"], ["objectives", "Objetivos"], ["concept", "Conceito criativo"],
                  ["audience", "Público prioritário"], ["arguments", "Argumentos"], ["hypotheses", "Hipóteses estratégicas"],
                  ["sales_phase", "Fase comercial"], ["goals", "Metas"]].map(([k, label]) => (
                  <div key={k} data-testid={`brief-${k}`}>
                    <span className={lbl}>{label}</span>
                    <textarea rows={3} className={field} value={brief[k] || ""} onChange={(e) => setBrief({ ...brief, [k]: e.target.value })} />
                  </div>
                ))}
              </div>
              <button onClick={saveBrief} data-testid="knowledge-save-brief"
                className="bg-accent-orange text-black font-bold text-xs px-6 py-3 rounded-full flex items-center gap-2">
                <Save className="w-4 h-4" /> Salvar briefing da campanha
              </button>
            </>
          )}
        </section>
      )}

      {tab === "global" && (
        <section className="space-y-4" data-testid="knowledge-global">
          <p className="text-xs text-neutral-400 max-w-3xl">
            Metodologias, frameworks e princípios de análise da Places. Entram em toda leitura, sem misturar dados
            confidenciais de clientes — é o jeito da casa de pensar, não o dado de ninguém.
          </p>
          <div className="space-y-2">
            {globalItems.map((g) => (
              <div key={g.id} className="border border-white/10 rounded-xl p-4 bg-[#121212]" data-testid={`global-${g.id}`}>
                <div className="flex items-center gap-2">
                  <span className="text-sm text-white">{g.title}</span>
                  <span className="text-[9px] uppercase tracking-widest border border-white/12 rounded-full px-2 py-0.5 text-neutral-400">{g.kind}</span>
                  <button onClick={() => delGlobal(g.id)} data-testid={`global-${g.id}-delete`} className="ml-auto text-neutral-600 hover:text-rose-400">
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
                <p className="text-[11px] text-neutral-500 mt-1.5 line-clamp-3 whitespace-pre-wrap">{g.content}</p>
              </div>
            ))}
          </div>
          <div className="border border-white/10 rounded-xl p-4 space-y-2">
            <div className="grid sm:grid-cols-2 gap-2">
              <input className={field} placeholder="Título (ex: Leitura de funil em loteamento)" value={newGlobal.title}
                onChange={(e) => setNewGlobal({ ...newGlobal, title: e.target.value })} data-testid="global-title" />
              <input className={field} placeholder="Tipo (Metodologia, Framework, Princípio)" value={newGlobal.kind}
                onChange={(e) => setNewGlobal({ ...newGlobal, kind: e.target.value })} />
            </div>
            <textarea className={field} rows={6} placeholder="Conteúdo do conhecimento proprietário" value={newGlobal.content}
              onChange={(e) => setNewGlobal({ ...newGlobal, content: e.target.value })} data-testid="global-content" />
            <button onClick={addGlobal} data-testid="global-add"
              className="bg-accent-orange text-black font-bold text-xs px-5 py-2.5 rounded-full flex items-center gap-1.5">
              <Plus className="w-3.5 h-3.5" /> Adicionar à inteligência global
            </button>
          </div>
        </section>
      )}

      {productId && data?.versions?.length > 0 && tab !== "global" && (
        <div className="text-[10px] text-neutral-600 flex items-center gap-1.5" data-testid="knowledge-versions">
          <History className="w-3 h-3" /> {data.versions.length} versão(ões) registradas ·
          última por {data.versions[0].author} em {new Date(data.versions[0].created_at).toLocaleDateString("pt-BR")}
        </div>
      )}
    </div>
  );
}
