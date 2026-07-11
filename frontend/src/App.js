import React from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { HelmetProvider } from "react-helmet-async";
import { LangProvider } from "@/lib/lang";
import { ContentProvider } from "@/lib/content";
import Layout from "@/components/places/Layout";
import AnalyticsLoader from "@/components/places/AnalyticsLoader";
import Home from "@/pages/Home";
import Sobre from "@/pages/Sobre";
import Servicos from "@/pages/Servicos";
import Cases from "@/pages/Cases";
import CaseDetail from "@/pages/CaseDetail";
import Insights from "@/pages/Insights";
import Carreiras from "@/pages/Carreiras";
import InsightDetail from "@/pages/InsightDetail";
import Contato from "@/pages/Contato";
import Timeline38Page from "@/pages/Timeline38Page";
import Privacidade from "@/pages/Privacidade";
import NotFound from "@/pages/NotFound";
import AdminApp from "@/admin/AdminApp";
import ClienteApp from "@/cliente/ClienteApp";

function App() {
  return (
    <HelmetProvider>
      <BrowserRouter>
        <ContentProvider>
          <AnalyticsLoader />
          <LangProvider>
            <Routes>
              <Route path="/admin/*" element={<AdminApp />} />
              <Route path="/cliente/*" element={<ClienteApp />} />
              <Route element={<Layout />}>
                <Route path="/" element={<Home />} />
                <Route path="/sobre" element={<Sobre />} />
                <Route path="/servicos" element={<Servicos />} />
                <Route path="/cases" element={<Cases />} />
                <Route path="/cases/:slug" element={<CaseDetail />} />
                <Route path="/insights" element={<Insights />} />
                <Route path="/insights/:slug" element={<InsightDetail />} />
                <Route path="/carreiras" element={<Carreiras />} />
                <Route path="/contato" element={<Contato />} />
                <Route path="/38-anos" element={<Timeline38Page />} />
                <Route path="/privacidade" element={<Privacidade />} />
                <Route path="*" element={<NotFound />} />
              </Route>
            </Routes>
          </LangProvider>
        </ContentProvider>
      </BrowserRouter>
    </HelmetProvider>
  );
}

export default App;
