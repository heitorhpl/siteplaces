import React, { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import { DatabaseBackup, Link2, Play, Download, CheckCircle2, AlertTriangle, Loader2 } from "lucide-react";

/**
 * Migração / Backup.
 *
 * Puxa o conteúdo completo de outro site Places (o antigo, no Emergent) para
 * este: banco inteiro + todos os arquivos. Também baixa o backup em ZIP.
 *
 * O acesso ao site antigo é autorizado pelo login no painel de lá: o botão
 * "Conectar" abre <origem>/api/admin/migration/handoff, que devolve um token
 * de uso temporário (6 h) no fim do endereço desta página. O token vai direto
 * para o servidor e some da barra de endereço. Ver backend/migration_pull.py.
 */
const DEFAULT_SOURCE = "https://agenciaplaces.com.br";

export default function Migration() {
  const [source, setSource] = useState(() => sessionStorage.getItem("migration_source") || DEFAULT_SOURCE);
  const [job, setJob] = useState(null);
  const [log, setLog] = useState([]);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(null);
  const [done, setDone] = useState(null);
  const [error, setError] = useState("");
  const started = useRef(false);

  const add = (line) => setLog((l) => [...l, `${new Date().toLocaleTimeString()}  ${line}`]);

  // Volta do site antigo com #migration_token=...
  useEffect(() => {
    if (started.current) return;
    const m = (window.location.hash || "").match(/migration_token=([^&]+)/);
    if (!m) return;
    started.current = true;
    const token = decodeURIComponent(m[1]);
    window.history.replaceState({}, "", window.location.pathname);
    const src = sessionStorage.getItem("migration_source") || DEFAULT_SOURCE;
    (async () => {
      setBusy(true);
      try {
        const { data } = await api.post("/admin/migration/pull/start", { source: src, token });
        setJob(data);
        add(`Conectado a ${data.source}: ${data.manifest.collections.length} coleções, ${data.manifest.files} arquivos.`);
      } catch (e) {
        setError(e?.response?.data?.detail || "Não foi possível conectar ao site antigo.");
      } finally {
        setBusy(false);
      }
    })();
  }, []);

  const connect = () => {
    const clean = source.trim().replace(/\/+$/, "");
    sessionStorage.setItem("migration_source", clean);
    const back = `${window.location.origin}/admin/migracao`;
    window.location.href = `${clean}/api/admin/migration/handoff?return_to=${encodeURIComponent(back)}`;
  };

  const runAll = async () => {
    if (!job) return;
    if (!window.confirm("Isto substitui o conteúdo deste site pelo do site antigo (banco e arquivos). Continuar?")) return;
    setBusy(true); setError(""); setDone(null);
    try {
      add("Copiando o banco de dados…");
      const { data: c } = await api.post("/admin/migration/pull/collections", { job_id: job.job_id }, { timeout: 0 });
      add(`Banco copiado: ${Object.keys(c.collections).length} coleções.`);
      let offset = 0;
      let total = job.manifest.files;
      let copied = 0;
      const failures = [];
      for (;;) {
        const { data: f } = await api.post("/admin/migration/pull/files", { job_id: job.job_id, offset, limit: 5 }, { timeout: 0 });
        copied += f.copied;
        total = f.total;
        failures.push(...f.failed, ...f.missing_at_source);
        setProgress({ copied, total });
        if (!f.remaining) break;
        offset = f.next_offset;
      }
      add(`Arquivos copiados: ${copied} de ${total}.`);
      if (failures.length) add(`Atenção: ${failures.length} arquivo(s) não copiados.`);
      add("Criando índices e conferindo…");
      const { data: fin } = await api.post("/admin/migration/pull/finish", { job_id: job.job_id }, { timeout: 0 });
      setDone({ ...fin, failures });
      add(fin.missing_total ? `${fin.missing_total} arquivo(s) citados no banco não estão no armazenamento.` : "Tudo conferido: nenhum arquivo faltando.");
    } catch (e) {
      setError(e?.response?.data?.detail || e.message || "Falha na migração.");
    } finally {
      setBusy(false);
    }
  };

  const card = "border border-neutral-800 rounded-2xl p-6 mb-6";
  const btn = "inline-flex items-center gap-2 bg-accent-yellow text-black px-5 py-3 rounded-full font-semibold hover:bg-white transition disabled:opacity-50";

  return (
    <div className="max-w-3xl" data-testid="migration-page">
      <h1 className="font-display text-3xl mb-2 flex items-center gap-3"><DatabaseBackup className="w-7 h-7" /> Migração / Backup</h1>
      <p className="text-neutral-400 text-sm mb-8">
        Copia todo o conteúdo de outro site Places para este: textos, coleções, leads, usuários, área do cliente e todos os arquivos.
      </p>

      <div className={card}>
        <div className="text-xs uppercase tracking-widest text-neutral-500 mb-2">1. Site de origem</div>
        <input value={source} onChange={(e) => setSource(e.target.value)} disabled={busy}
          className="w-full bg-transparent border border-neutral-700 rounded-full px-5 py-3 mb-4" data-testid="migration-source" />
        <button onClick={connect} disabled={busy} className={btn} data-testid="migration-connect">
          <Link2 className="w-4 h-4" /> Conectar ao site de origem
        </button>
        <p className="text-xs text-neutral-500 mt-3">Abre o painel do site de origem; se pedir, entre com seu login de lá. Você volta para cá automaticamente.</p>
      </div>

      {job && (
        <div className={card}>
          <div className="text-xs uppercase tracking-widest text-neutral-500 mb-2">2. Conteúdo encontrado em {job.source}</div>
          <div className="text-sm mb-1">{job.manifest.collections.filter((c) => c.exported).length} coleções · {job.manifest.files} arquivos
            {job.manifest.db?.data_mb != null && <> · banco com {job.manifest.db.data_mb} MB</>}</div>
          <details className="text-xs text-neutral-400 mb-4">
            <summary className="cursor-pointer">Ver coleções</summary>
            <ul className="mt-2 columns-2">
              {job.manifest.collections.map((c) => <li key={c.name}>{c.name}: {c.count}</li>)}
            </ul>
          </details>
          <div className="flex flex-wrap gap-3">
            <button onClick={runAll} disabled={busy} className={btn} data-testid="migration-run">
              {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />} Copiar tudo para este site
            </button>
            <a href={`${job.source}/api/admin/migration/collections.zip`} target="_blank" rel="noreferrer"
              className="inline-flex items-center gap-2 border border-neutral-700 px-5 py-3 rounded-full text-sm hover:border-white">
              <Download className="w-4 h-4" /> Baixar backup do banco (ZIP)
            </a>
          </div>
          <p className="text-xs text-neutral-500 mt-3">O ZIP do banco é baixado direto do site de origem (precisa estar logado lá). Os arquivos de mídia ficam no armazenamento deste site depois da cópia.</p>
        </div>
      )}

      {progress && (
        <div className={card}>
          <div className="text-xs uppercase tracking-widest text-neutral-500 mb-2">Arquivos</div>
          <div className="h-2 bg-neutral-800 rounded-full overflow-hidden mb-2">
            <div className="h-full bg-accent-yellow" style={{ width: `${progress.total ? Math.round((progress.copied / progress.total) * 100) : 100}%` }} />
          </div>
          <div className="text-sm text-neutral-400">{progress.copied} de {progress.total}</div>
        </div>
      )}

      {done && (
        <div className={`${card} ${done.missing_total || done.failures.length ? "border-accent-orange" : "border-green-600"}`} data-testid="migration-done">
          <div className="flex items-center gap-2 font-semibold mb-2">
            {done.missing_total || done.failures.length ? <AlertTriangle className="w-5 h-5 text-accent-orange" /> : <CheckCircle2 className="w-5 h-5 text-green-500" />}
            Migração concluída
          </div>
          {!!done.missing_total && <div className="text-sm text-neutral-400">Arquivos faltando: {done.missing_files.join(", ")}</div>}
        </div>
      )}

      {error && <div className="text-accent-orange text-sm mb-6" data-testid="migration-error">{error}</div>}

      {!!log.length && (
        <pre className="text-xs text-neutral-400 bg-black/40 rounded-xl p-4 whitespace-pre-wrap">{log.join("\n")}</pre>
      )}
    </div>
  );
}
