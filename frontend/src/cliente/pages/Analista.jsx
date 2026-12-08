import React, { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { BrainCircuit, Send, Loader2, Database, AlertTriangle, Sparkles } from "lucide-react";
import { clientApi } from "../lib/api";
import ScopeFilter from "../components/ScopeFilter";

/** Consulta inteligente: pergunta sobre os próprios dados, com fontes declaradas. */
export default function Analista() {
  const [scope, setScope] = useState({ product_id: "", contract_id: "", campaign_id: "", frm: "", to: "" });
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [suggestions, setSuggestions] = useState([]);
  const [sessionId, setSessionId] = useState("");
  const [busy, setBusy] = useState(false);
  const endRef = useRef(null);

  useEffect(() => { clientApi.get("/analyst/suggestions").then(({ data }) => setSuggestions(data.questions || [])); }, []);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, busy]);

  const ask = async (text) => {
    const q = (text || question).trim();
    if (!q || busy) return;
    setQuestion("");
    setMessages((m) => [...m, { role: "user", content: q }]);
    setBusy(true);
    try {
      const { data } = await clientApi.post("/analyst/ask", { question: q, session_id: sessionId, ...scope });
      setSessionId(data.session_id);
      setMessages((m) => [...m, { role: "assistant", content: data.answer, sources: data.sources, gaps: data.gaps }]);
    } catch (e) {
      setMessages((m) => [...m, { role: "assistant", content: "Não consegui analisar agora. Tente novamente em instantes." }]);
    }
    setBusy(false);
  };

  return (
    <div className="space-y-5" data-testid="cliente-analista">
      <header>
        <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-accent-orange flex items-center gap-1.5">
          <BrainCircuit className="w-3 h-3" /> Consulta inteligente
        </div>
        <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight">Pergunte aos seus dados</h1>
        <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl">
          A análise usa apenas os dados da sua conta, diz quais fontes usou e avisa quando falta informação para concluir.
          Nenhuma resposta é escrita sem número por trás.
        </p>
      </header>

      <ScopeFilter value={scope} onChange={setScope} testid="analista" />

      <section className="rounded-3xl border border-white/10 bg-[#101010] p-4 sm:p-5" data-testid="analista-conversa">
        <div className="space-y-3 max-h-[52vh] overflow-y-auto pr-1">
          {!messages.length && (
            <div className="text-center py-8">
              <Sparkles className="w-7 h-7 mx-auto text-neutral-700" />
              <div className="font-display text-base mt-2 text-neutral-300">Comece por uma dessas perguntas</div>
              <div className="flex flex-wrap justify-center gap-1.5 mt-3">
                {suggestions.map((s, i) => (
                  <button key={i} onClick={() => ask(s)} data-testid={`analista-sugestao-${i}`}
                    className="text-[11px] text-left border border-white/12 hover:border-accent-orange/60 text-neutral-300 px-3 py-2 rounded-xl transition-colors max-w-sm">
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m, i) => (
            <motion.div key={i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
              data-testid={`analista-msg-${m.role}-${i}`}
              className={`max-w-[92%] sm:max-w-[80%] rounded-2xl px-4 py-3 ${
                m.role === "user" ? "ml-auto bg-accent-orange/15 border border-accent-orange/30" : "bg-[#171717] border border-white/8"}`}>
              <div className="text-xs sm:text-sm text-neutral-100 whitespace-pre-wrap leading-relaxed">{m.content}</div>
              {m.sources?.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5 mt-2 pt-2 border-t border-white/5">
                  <Database className="w-3 h-3 text-neutral-600" />
                  {m.sources.map((s) => (
                    <span key={s} className="text-[9px] uppercase tracking-widest text-neutral-500 border border-white/10 rounded-full px-2 py-0.5">{s}</span>
                  ))}
                </div>
              )}
              {m.gaps?.length > 0 && (
                <div className="text-[10px] text-accent-yellow/80 mt-1.5 flex items-start gap-1">
                  <AlertTriangle className="w-3 h-3 mt-0.5 shrink-0" /> sem dado para: {m.gaps.slice(0, 6).join(", ")}
                </div>
              )}
            </motion.div>
          ))}
          {busy && (
            <div className="flex items-center gap-2 text-xs text-neutral-500" data-testid="analista-carregando">
              <Loader2 className="w-3.5 h-3.5 animate-spin text-accent-orange" /> cruzando os dados da conta…
            </div>
          )}
          <div ref={endRef} />
        </div>

        <div className="flex gap-2 mt-4">
          <input value={question} onChange={(e) => setQuestion(e.target.value)} onKeyDown={(e) => e.key === "Enter" && ask()}
            data-testid="analista-input" placeholder="Ex: qual produto teve o melhor custo por venda neste ciclo?"
            className="flex-1 bg-black/50 border border-white/12 rounded-full px-5 py-3 text-sm text-white focus:border-accent-orange outline-none" />
          <button onClick={() => ask()} disabled={busy} data-testid="analista-enviar"
            className="bg-gradient-to-r from-accent-orange to-accent-yellow text-black font-bold px-5 py-3 rounded-full flex items-center gap-1.5 disabled:opacity-50">
            {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
          </button>
        </div>
      </section>
    </div>
  );
}
