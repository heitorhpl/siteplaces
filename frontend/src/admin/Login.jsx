import React, { useEffect, useState } from "react";
import { Sparkles, Mail, Loader2, ArrowLeft } from "lucide-react";
import { api } from "./lib/api";

/**
 * Login do painel.
 * - Código por e-mail (backend/auth_email.py): aparece quando o servidor tem envio de e-mail.
 * - Google (backend/auth_google.py): aparece quando o servidor tem login Google (Emergent ou OAuth próprio).
 * O servidor diz o que está ativo em GET /api/auth/methods. Se a rota não existir
 * (servidor antigo), mostra só o Google, como antes.
 */
export default function Login() {
  const [methods, setMethods] = useState(null);
  const [step, setStep] = useState("email");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  useEffect(() => {
    api.get("/auth/methods")
      .then(({ data }) => setMethods(data))
      .catch(() => setMethods({ email_code: false, google: true }));
  }, []);

  const handleGoogle = () => {
    const redirectUrl = window.location.origin + "/admin/callback";
    // O servidor decide o provedor (Emergent ou Google OAuth próprio) — ver backend/auth_google.py
    window.location.href = `${process.env.REACT_APP_BACKEND_URL}/api/auth/google/start?redirect=${encodeURIComponent(redirectUrl)}`;
  };

  const sendCode = async (e) => {
    e?.preventDefault();
    setError(""); setInfo(""); setBusy(true);
    try {
      const { data } = await api.post("/auth/email/start", { email });
      setInfo(data?.message || "Se este e-mail tiver acesso, o código chega em instantes.");
      setStep("code");
    } catch (err) {
      setError(err?.response?.data?.detail || "Não foi possível enviar o código.");
    } finally {
      setBusy(false);
    }
  };

  const verify = async (e) => {
    e.preventDefault();
    setError(""); setBusy(true);
    try {
      await api.post("/auth/email/verify", { email, code });
      window.location.href = "/admin";
    } catch (err) {
      setError(err?.response?.data?.detail || "Código inválido.");
      setBusy(false);
    }
  };

  const input = "w-full bg-transparent border border-neutral-700 rounded-full px-5 py-4 text-white placeholder-neutral-500 focus:outline-none focus:border-accent-yellow";
  const primary = "w-full bg-accent-yellow text-black px-6 py-4 font-semibold flex items-center justify-center gap-3 rounded-full hover:bg-white transition disabled:opacity-60";

  return (
    <div className="min-h-screen theme-dark grain flex items-center justify-center p-6 relative overflow-hidden">
      <div className="shape-blob bg-accent-yellow w-[400px] h-[400px] top-0 left-0 opacity-30" />
      <div className="shape-blob bg-accent-orange w-[400px] h-[400px] bottom-0 right-0 opacity-30" />
      <div className="relative max-w-md w-full">
        <div className="font-display text-5xl tracking-tighter mb-2">places<span className="text-accent-orange">.</span></div>
        <div className="text-xs uppercase tracking-widest text-neutral-400 mb-8">CMS / Painel admin</div>
        <h1 className="font-display text-4xl leading-tight mb-3">Acesso restrito.</h1>

        {!methods && <Loader2 className="w-6 h-6 animate-spin text-accent-yellow" />}

        {methods?.email_code && step === "email" && (
          <form onSubmit={sendCode} className="space-y-3">
            <p className="text-neutral-400 mb-6 text-sm">Informe o e-mail autorizado. Enviaremos um código de acesso.</p>
            <input type="email" required autoFocus value={email} onChange={(e) => setEmail(e.target.value)}
              placeholder="voce@agenciaplaces.com.br" className={input} data-testid="login-email" />
            <button type="submit" disabled={busy} className={primary} data-testid="login-email-send">
              {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Mail className="w-4 h-4" />}
              Enviar código
            </button>
          </form>
        )}

        {methods?.email_code && step === "code" && (
          <form onSubmit={verify} className="space-y-3">
            <p className="text-neutral-400 mb-6 text-sm">{info} Enviado para <span className="text-white">{email}</span>.</p>
            <input inputMode="numeric" autoComplete="one-time-code" required autoFocus maxLength={6}
              value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
              placeholder="000000" className={`${input} text-center text-2xl tracking-[0.5em]`} data-testid="login-code" />
            <button type="submit" disabled={busy || code.length !== 6} className={primary} data-testid="login-code-verify">
              {busy && <Loader2 className="w-4 h-4 animate-spin" />}
              Entrar
            </button>
            <div className="flex justify-between text-xs text-neutral-400 pt-2">
              <button type="button" onClick={() => { setStep("email"); setCode(""); setError(""); }} className="flex items-center gap-1 hover:text-white">
                <ArrowLeft className="w-3 h-3" /> Trocar e-mail
              </button>
              <button type="button" onClick={sendCode} disabled={busy} className="hover:text-white">Reenviar código</button>
            </div>
          </form>
        )}

        {error && <div className="mt-4 text-sm text-accent-orange" data-testid="login-error">{error}</div>}

        {methods?.google && step === "email" && (
          <div className={methods.email_code ? "mt-8 pt-8 border-t border-neutral-800" : ""}>
            {!methods.email_code && (
              <p className="text-neutral-400 mb-10 text-sm">Faça login com a conta Google autorizada para gerenciar todo o conteúdo do site.</p>
            )}
            <button onClick={handleGoogle} data-testid="login-google"
              className={methods.email_code
                ? "w-full border border-neutral-700 text-white px-6 py-4 font-semibold flex items-center justify-center gap-3 rounded-full hover:border-white transition"
                : primary}>
              <Sparkles className="w-4 h-4" />
              Entrar com Google
            </button>
          </div>
        )}

        {methods && !methods.email_code && !methods.google && (
          <p className="text-neutral-400 text-sm">Nenhuma forma de login está configurada no servidor.</p>
        )}

        <div className="mt-6 text-xs text-neutral-500">Apenas e-mails autorizados podem acessar.</div>
      </div>
    </div>
  );
}
