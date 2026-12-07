import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Folder, ExternalLink, FolderOpen, Building2, HardDrive, AlertCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { clientApi } from "../lib/api";

/**
 * Arquivo de Entregas — uma pasta do Google Drive por produto, compartilhada
 * pela Places. As pastas antigas do servidor seguem listadas abaixo.
 */
export default function Arquivo() {
  const [products, setProducts] = useState([]);
  const [folders, setFolders] = useState([]);

  useEffect(() => {
    clientApi.get("/intel/products").then(({ data }) => setProducts(data || [])).catch(() => setProducts([]));
    clientApi.get("/archive").then(({ data }) => setFolders(data || [])).catch(() => setFolders([]));
  }, []);

  const withDrive = products.filter((p) => p.drive_folder_url);
  const withoutDrive = products.filter((p) => !p.drive_folder_url);

  return (
    <div className="space-y-6" data-testid="cliente-arquivo-page">
      <header>
        <div className="text-[10px] uppercase tracking-widest font-semibold text-accent-orange flex items-center gap-1.5">
          <HardDrive className="w-3 h-3" /> Repositório
        </div>
        <h1 className="font-display text-2xl sm:text-3xl lg:text-4xl tracking-tight text-white">Arquivo de Entregas</h1>
        <p className="text-xs sm:text-sm text-neutral-400 mt-1 max-w-3xl">
          Cada produto tem a sua pasta no Google Drive, compartilhada com você — todo material entregue fica lá,
          na versão final e em alta resolução.
        </p>
      </header>

      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4" data-testid="arquivo-produtos">
        {withDrive.map((p, i) => (
          <motion.a key={p.id} href={p.drive_folder_url} target="_blank" rel="noopener noreferrer"
            initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}
            data-testid={`arquivo-produto-${p.id}`}
            className="group border border-white/10 rounded-2xl p-5 bg-[#121212] hover:border-accent-orange hover:bg-accent-orange/[0.05] transition-all">
            <div className="flex justify-between items-start mb-3">
              <div className="w-10 h-10 rounded-xl bg-accent-orange/15 border border-accent-orange/30 flex items-center justify-center text-accent-orange group-hover:bg-accent-orange group-hover:text-black transition-colors">
                <Folder className="w-5 h-5 group-hover:hidden" />
                <FolderOpen className="w-5 h-5 hidden group-hover:block" />
              </div>
              <ExternalLink className="w-4 h-4 text-neutral-500 group-hover:text-accent-orange transition-colors" />
            </div>
            <div className="font-display text-lg leading-tight text-white">{p.name}</div>
            <div className="text-[10px] uppercase tracking-widest text-neutral-500 mt-1">
              {[p.type, p.stage].filter(Boolean).join(" · ") || "produto"}
            </div>
            <div className="text-[11px] text-accent-yellow mt-3">Abrir pasta no Google Drive</div>
          </motion.a>
        ))}

        {withoutDrive.map((p) => (
          <div key={p.id} data-testid={`arquivo-produto-sem-pasta-${p.id}`}
            className="border border-dashed border-white/12 rounded-2xl p-5">
            <div className="w-10 h-10 rounded-xl bg-white/[0.03] border border-white/10 grid place-items-center mb-3">
              <Building2 className="w-5 h-5 text-neutral-500" />
            </div>
            <div className="font-display text-lg leading-tight text-neutral-300">{p.name}</div>
            <div className="text-[11px] text-neutral-500 mt-2 flex items-start gap-1.5">
              <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
              <span>
                Pasta ainda não vinculada. Cole o link compartilhado na{" "}
                <Link to="/cliente/produtos" className="text-accent-yellow underline">ficha do produto</Link>.
              </span>
            </div>
          </div>
        ))}

        {!products.length && (
          <div className="col-span-full text-sm text-neutral-500 border border-dashed border-white/10 rounded-2xl p-10 text-center">
            Nenhum produto cadastrado ainda — crie em <Link to="/cliente/produtos" className="text-accent-orange">Conta › Produtos</Link>.
          </div>
        )}
      </div>

      {folders.length > 0 && (
        <section data-testid="arquivo-pastas-agencia">
          <div className="text-[10px] uppercase tracking-widest font-semibold text-neutral-500 mb-2">
            Outras pastas da agência
          </div>
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-3">
            {folders.map((f) => (
              <a key={f.id} href={f.url || "#"} target={f.url ? "_blank" : undefined} rel="noopener noreferrer"
                data-testid={`archive-folder-${f.id}`}
                className="group border border-white/10 rounded-xl p-4 hover:border-accent-orange transition-colors">
                <div className="flex items-center gap-2">
                  <Folder className="w-4 h-4 text-accent-orange" />
                  <span className="text-sm text-white truncate flex-1">{f.name}</span>
                  <ExternalLink className="w-3.5 h-3.5 text-neutral-500 group-hover:text-accent-orange" />
                </div>
                {f.category && <div className="text-[10px] uppercase tracking-widest text-neutral-500 mt-1">{f.category}</div>}
              </a>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
