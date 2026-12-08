import React from "react";
import { Routes, Route, Navigate, useLocation } from "react-router-dom";
import { ClientAuthProvider } from "./lib/auth";
import { Toaster } from "sonner";
import ClientLogin from "./Login";
import ClientAuthCallback from "./AuthCallback";
import ClientLayout from "./Layout";
import Dashboard from "./pages/Dashboard";
import Inteligencia from "./pages/Inteligencia";
import LeituraPesquisa from "./pages/LeituraPesquisa";
import Tendencias from "./pages/Tendencias";
import Publicacoes from "./pages/Publicacoes";
import Demandar from "./pages/Demandar";
import Produtos from "./pages/Produtos";
import RelatorioEntregas from "./pages/RelatorioEntregas";
import Projetos from "./pages/Projetos";
import Documentos from "./pages/Documentos";
import Financeiro from "./pages/Financeiro";
import Acompanhamento from "./pages/Acompanhamento";
import Demandas from "./pages/Demandas";
import RadarOrulo from "./pages/RadarOrulo";
import RadarFipeZap from "./pages/RadarFipeZap";
import IBGE from "./pages/IBGE";
import Arquivo from "./pages/Arquivo";
import Talkie from "./pages/Talkie";
import Governanca from "./pages/Governanca";
import Aprovacoes from "./pages/Aprovacoes";
import Estrutura from "./pages/Estrutura";
import BI from "./pages/BI";
import Dados from "./pages/Dados";
import Fechamentos from "./pages/Fechamentos";
import Movimentos from "./pages/Movimentos";
import Radar from "./pages/Radar";
import Alertas from "./pages/Alertas";
import Analista from "./pages/Analista";

export default function ClienteApp() {
  const location = useLocation();
  // Detect OAuth callback in hash and redirect to /cliente/callback which handles it
  if (location.hash?.includes("session_id=") && !location.pathname.includes("callback")) {
    return <ClientAuthCallback />;
  }
  return (
    <ClientAuthProvider>
      <Toaster position="top-right" richColors theme="dark" />
      <Routes>
        <Route path="login" element={<ClientLogin />} />
        <Route path="callback" element={<ClientAuthCallback />} />
        <Route element={<ClientLayout />}>
          <Route index element={<Dashboard />} />
          <Route path="fechamentos" element={<Fechamentos />} />
          <Route path="movimentos" element={<Movimentos />} />
          <Route path="radar" element={<Radar />} />
          <Route path="alertas" element={<Alertas />} />
          <Route path="analista" element={<Analista />} />
          <Route path="inteligencia" element={<Inteligencia />} />
          <Route path="leitura-pesquisa" element={<LeituraPesquisa />} />
          <Route path="tendencias" element={<Tendencias />} />
          <Route path="publicacoes" element={<Publicacoes />} />
          <Route path="produtos" element={<Produtos />} />
          <Route path="relatorio-entregas" element={<RelatorioEntregas />} />
          <Route path="demandar/:kind" element={<Demandar />} />
          <Route path="projetos" element={<Projetos />} />
          <Route path="documentos" element={<Documentos />} />
          <Route path="financeiro" element={<Financeiro />} />
          <Route path="acompanhamento" element={<Acompanhamento />} />
          <Route path="demandas" element={<Demandas />} />
          <Route path="arquivo" element={<Arquivo />} />
          <Route path="radar-orulo" element={<RadarOrulo />} />
          <Route path="radar-fipezap" element={<RadarFipeZap />} />
          <Route path="ibge" element={<IBGE />} />
          <Route path="talkie" element={<Talkie />} />
          <Route path="aprovacoes" element={<Aprovacoes />} />
          <Route path="estrutura" element={<Estrutura />} />
          <Route path="bi" element={<BI />} />
          <Route path="dados" element={<Dados />} />
          <Route path="governanca/:section" element={<Governanca />} />
        </Route>
        <Route path="*" element={<Navigate to="/cliente" replace />} />
      </Routes>
    </ClientAuthProvider>
  );
}
