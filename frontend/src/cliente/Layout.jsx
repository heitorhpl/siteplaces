import React, { useState, useEffect } from "react";
import { NavLink, Outlet, Navigate, Link, useLocation, useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { toast } from "sonner";
import {
  LayoutDashboard, FolderKanban, FileText, TrendingUp, GitBranch, Send,
  MessageCircleQuestion, Building2, LogOut, Menu, X, Bell, ExternalLink,
  Radar, LineChart, MapPin, MessageCircle, FolderArchive, BrainCircuit, ScanSearch,
  Compass, BookOpen, ListChecks, Image, CalendarDays, Megaphone, Sparkles,
  Calculator, AlertTriangle, Zap, Rocket, GraduationCap, Stamp, ChevronDown,
  Presentation, Handshake, Route, Sprout, Users, Network, Gauge, Database,
  FileBarChart, Lightbulb,
} from "lucide-react";
import { useClientAuth } from "./lib/auth";
import { clientApi } from "./lib/api";
import HectorBot from "./components/HectorBot";
import NPSModal from "./components/NPSModal";

// Menu agrupado em 5 categorias, com Demandar no topo: é a ação mais
// frequente do cliente. Conta (relação com a agência), Inteligência (dados do
// cliente), Projetos (execução) e Mercado (dados externos).
const NAV_GROUPS = [
  {
    group: "Demandar",
    compact: true,
    items: [
      { to: "/cliente/demandar/peca", label: "Demandar Peça/Material", icon: Image, testid: "cliente-nav-demandar-peca" },
      { to: "/cliente/demandar/reuniao", label: "Demandar Reunião", icon: CalendarDays, testid: "cliente-nav-demandar-reuniao" },
      { to: "/cliente/demandar/acao", label: "Demandar Ação", icon: Zap, testid: "cliente-nav-demandar-acao" },
      { to: "/cliente/demandar/campanha", label: "Demandar Campanha", icon: Rocket, testid: "cliente-nav-demandar-campanha" },
      { to: "/cliente/demandar/estrategia", label: "Demandar Estratégia", icon: Compass, testid: "cliente-nav-demandar-estrategia" },
      { to: "/cliente/demandar/midia", label: "Demandar Mídia", icon: Megaphone, testid: "cliente-nav-demandar-midia" },
      { to: "/cliente/demandar/branding", label: "Demandar Branding/Conceito", icon: Sparkles, testid: "cliente-nav-demandar-branding" },
      { to: "/cliente/demandar/cotacao", label: "Demandar Cotação (Produção)", icon: Calculator, testid: "cliente-nav-demandar-cotacao" },
      { to: "/cliente/demandar/consultoria", label: "Demandar Consultoria", icon: GraduationCap, testid: "cliente-nav-demandar-consultoria" },
      { to: "/cliente/demandar/feedback", label: "Dar Feedback", icon: MessageCircle, testid: "cliente-nav-demandar-feedback" },
      { to: "/cliente/demandar/reclamacao", label: "Fazer Reclamação", icon: AlertTriangle, testid: "cliente-nav-demandar-reclamacao" },
      { to: "/cliente/aprovacoes", label: "Aprovações", icon: Stamp, badge: "approvals", testid: "cliente-nav-aprovacoes" },
      { to: "/cliente/demandas", label: "Minhas Demandas", icon: Send, testid: "cliente-nav-demandas" },
    ],
  },
  {
    group: "Estratégia",
    items: [
      { to: "/cliente/fechamentos", label: "Fechamento Mensal", icon: FileBarChart, testid: "cliente-nav-fechamentos" },
      { to: "/cliente/movimentos", label: "Próximos Movimentos", icon: Lightbulb, testid: "cliente-nav-movimentos" },
      { to: "/cliente/radar", label: "Radar de Mercado", icon: Radar, testid: "cliente-nav-radar" },
      { to: "/cliente/analista", label: "Perguntar aos Dados", icon: BrainCircuit, testid: "cliente-nav-analista" },
      { to: "/cliente/alertas", label: "Central de Alertas", icon: Bell, badge: "alerts", testid: "cliente-nav-alertas" },
    ],
  },
  {
    group: "Conta",
    items: [
      { to: "/cliente", end: true, label: "Visão Geral", icon: LayoutDashboard, testid: "cliente-nav-dashboard" },
      { to: "/cliente/produtos", label: "Produtos", icon: Building2, testid: "cliente-nav-produtos" },
      { to: "/cliente/estrutura", label: "Estrutura da Conta", icon: Network, testid: "cliente-nav-estrutura" },
      { to: "/cliente/dados", label: "Dados & Integrações", icon: Database, testid: "cliente-nav-dados" },
      { to: "/cliente/documentos", label: "Documentos & Contrato", icon: FileText, testid: "cliente-nav-documentos" },
      { to: "/cliente/financeiro", label: "Financeiro", icon: TrendingUp, testid: "cliente-nav-financeiro" },
      { key: "archive", to: "/cliente/arquivo", label: "Arquivo de Entregas", icon: FolderArchive, testid: "cliente-nav-arquivo" },
      { to: "/cliente/relatorio-entregas", label: "Relatório de Entregas", icon: ListChecks, testid: "cliente-nav-relatorio-entregas" },
    ],
  },
  {
    group: "Inteligência",
    items: [
      { to: "/cliente/bi", label: "Resultados & Retorno", icon: Gauge, testid: "cliente-nav-bi" },
      { to: "/cliente/inteligencia", label: "Funil & Dashboards", icon: BrainCircuit, testid: "cliente-nav-inteligencia" },
      { to: "/cliente/leitura-pesquisa", label: "Leitura de Pesquisa", icon: ScanSearch, testid: "cliente-nav-leitura-pesquisa" },
      { to: "/cliente/tendencias", label: "Tendências WGSN", icon: Compass, testid: "cliente-nav-tendencias" },
      { key: "talkie", to: "/cliente/talkie", label: "Pesquisas Talkie", icon: MessageCircle, testid: "cliente-nav-talkie" },
      { to: "/cliente/publicacoes", label: "Publicações Exclusivas", icon: BookOpen, badge: "publications", testid: "cliente-nav-publicacoes" },
    ],
  },
  {
    group: "Projetos",
    items: [
      { to: "/cliente/projetos", label: "Projetos & Campanhas", icon: FolderKanban, testid: "cliente-nav-projetos" },
      { to: "/cliente/acompanhamento", label: "Acompanhamento", icon: GitBranch, testid: "cliente-nav-acompanhamento" },
    ],
  },
  {
    group: "Mercado",
    items: [
      { key: "orulo", to: "/cliente/radar-orulo", label: "Radar Órulo", icon: Radar, testid: "cliente-nav-orulo" },
      { key: "fipezap", to: "/cliente/radar-fipezap", label: "Radar FipeZap", icon: LineChart, testid: "cliente-nav-fipezap" },
      { key: "ibge", to: "/cliente/ibge", label: "IBGE Demográfico", icon: MapPin, testid: "cliente-nav-ibge" },
    ],
  },
  {
    group: "Governança",
    compact: true,
    items: [
      { to: "/cliente/governanca/apresentacoes", label: "Apresentações da Empresa", icon: Presentation, testid: "cliente-nav-gov-apresentacoes" },
      { to: "/cliente/governanca/sla", label: "Service Level Agreement", icon: Handshake, testid: "cliente-nav-gov-sla" },
      { to: "/cliente/governanca/regras", label: "Regras Operacionais", icon: Route, testid: "cliente-nav-gov-regras" },
      { to: "/cliente/governanca/cultura", label: "Cultura Organizacional", icon: Sprout, testid: "cliente-nav-gov-cultura" },
    ],
  },
];

export default function ClientLayout() {
  const { user, loading, logout } = useClientAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [hectorOpen, setHectorOpen] = useState(false);
  const [features, setFeatures] = useState({});
  const [pendingNps, setPendingNps] = useState([]);
  const [npsOpen, setNpsOpen] = useState(false);
  const [unreadPubs, setUnreadPubs] = useState(0);
  const [pendingApprovals, setPendingApprovals] = useState(0);
  const [unreadAlerts, setUnreadAlerts] = useState(0);
  const [account, setAccount] = useState(null);
  const [collapsed, setCollapsed] = useState(() => {
    try { return JSON.parse(localStorage.getItem("places_nav_collapsed") || "{}"); } catch { return {}; }
  });

  const toggleGroup = (name) => setCollapsed((c) => {
    const next = { ...c, [name]: !c[name] };
    localStorage.setItem("places_nav_collapsed", JSON.stringify(next));
    return next;
  });
  const { pathname } = useLocation();
  const navigate = useNavigate();

  const loadNps = () => clientApi.get("/nps").then(({ data }) => setPendingNps((data || []).filter((n) => !n.responded && n.status !== "closed"))).catch(() => {});
  const loadApprovals = () => clientApi.get("/approvals", { params: { status: "pendente" } })
    .then(({ data }) => setPendingApprovals((data?.items || []).length)).catch(() => {});
  const loadPubs = () => clientApi.get("/publications/unread").then(({ data }) => { setUnreadPubs(data?.unread || 0); return data; }).catch(() => null);
  const loadAlerts = () => clientApi.get("/notifications", { params: { unread_only: true } })
    .then(({ data }) => setUnreadAlerts((data?.items || []).length)).catch(() => {});

  useEffect(() => {
    if (user) {
      clientApi.get("/features").then(({ data }) => setFeatures(data)).catch(() => {});
      loadNps();
      loadApprovals();
      loadAlerts();
      clientApi.get("/account").then(({ data }) => setAccount(data)).catch(() => {});
      // Aviso de publicação nova no login — uma vez por sessão.
      loadPubs().then((data) => {
        if (!data?.unread || sessionStorage.getItem("places_pub_notified")) return;
        sessionStorage.setItem("places_pub_notified", "1");
        toast(`${data.unread} publicação exclusiva nova`, {
          description: data.latest?.title || "Material novo da Places disponível para você.",
          duration: 9000,
          action: { label: "Ver agora", onClick: () => navigate("/cliente/publicacoes") },
        });
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  // A página de publicações avisa quando o cliente abre um PDF.
  useEffect(() => {
    const onRead = () => loadPubs();
    const onApproved = () => loadApprovals();
    const onAlerts = () => loadAlerts();
    window.addEventListener("places:publications-read", onRead);
    window.addEventListener("places:approvals-changed", onApproved);
    window.addEventListener("places:notifications-changed", onAlerts);
    return () => {
      window.removeEventListener("places:publications-read", onRead);
      window.removeEventListener("places:approvals-changed", onApproved);
      window.removeEventListener("places:notifications-changed", onAlerts);
    };
  }, []);

  // Leitura de adoção: registra a página visitada para a Places entender uso real.
  useEffect(() => {
    if (!user) return;
    clientApi.post("/activity", { page: pathname, action: "view" }).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname, user]);

  useEffect(() => {
    if (pathname.endsWith("/publicacoes")) loadPubs();
  }, [pathname]);

  // Itens com `key` dependem do feature flag do cliente; grupo vazio some.
  const GROUPS = NAV_GROUPS
    .map((g) => ({ ...g, items: g.items.filter((n) => !n.key || features[n.key]) }))
    .filter((g) => g.items.length);

  const hasPendingNps = pendingNps.length > 0;

  if (loading) return <div className="min-h-screen theme-dark flex items-center justify-center text-neutral-400">Carregando…</div>;
  if (!user) return <Navigate to="/cliente/login" replace />;

  return (
    <div className="min-h-screen bg-[#0B0B0B] text-white">
      {/* SIDEBAR (desktop) */}
      <aside className="hidden lg:flex fixed inset-y-0 left-0 w-64 flex-col border-r border-white/5 bg-black z-30">
        <Link to="/" className="p-6 border-b border-white/5 block">
          <div className="font-display text-2xl tracking-tighter">places<span className="text-accent-orange">.</span></div>
          <div className="text-[10px] uppercase tracking-widest text-neutral-500 mt-1">Área do Cliente</div>
        </Link>
        <nav className="flex-1 overflow-y-auto py-4 px-3 no-scrollbar space-y-0.5">
          {GROUPS.map((g) => {
            const isOpen = !collapsed[g.group];
            const groupBadge = g.items.reduce((n, it) => n + (it.badge === "publications" ? unreadPubs : it.badge === "approvals" ? pendingApprovals : it.badge === "alerts" ? unreadAlerts : 0), 0);
            return (
              <div key={g.group} className="mb-3">
                <button onClick={() => toggleGroup(g.group)} data-testid={`nav-group-${g.group.toLowerCase()}`}
                  className="w-full flex items-center gap-1.5 px-3 pb-1.5 text-[10px] uppercase tracking-[0.18em] font-bold text-neutral-600 hover:text-accent-orange transition-colors">
                  <ChevronDown className={`w-3 h-3 shrink-0 transition-transform duration-300 ${isOpen ? "" : "-rotate-90"}`} />
                  <span className="flex-1 text-left">{g.group}</span>
                  {!isOpen && groupBadge > 0 && (
                    <span className="min-w-[16px] h-[16px] px-1 rounded-full bg-accent-yellow text-black text-[9px] font-bold grid place-items-center">{groupBadge}</span>
                  )}
                </button>
                <AnimatePresence initial={false}>
                  {isOpen && (
                    <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.22, ease: "easeOut" }} className="overflow-hidden">
                      {g.items.map((n) => (
                        <NavLink
                          key={n.to} to={n.to} end={n.end}
                          data-testid={n.testid}
                          className={({ isActive }) => `flex items-center gap-2 rounded-lg transition ${g.compact ? "px-2.5 py-1.5 text-[11px]" : "px-3 py-2.5 text-sm"} ${isActive ? "bg-accent-orange text-black font-semibold" : "text-neutral-300 hover:bg-white/5"}`}
                        >
                          <n.icon className={`${g.compact ? "w-3.5 h-3.5" : "w-4 h-4"} shrink-0`} />
                          <span className="flex-1 truncate whitespace-nowrap">{n.label}</span>
                          {n.badge === "publications" && unreadPubs > 0 && (
                            <span data-testid="nav-badge-publicacoes"
                              className="shrink-0 min-w-[18px] h-[18px] px-1 rounded-full bg-accent-yellow text-black text-[10px] font-bold grid place-items-center">
                              {unreadPubs}
                            </span>
                          )}
                          {n.badge === "approvals" && pendingApprovals > 0 && (
                            <span data-testid="nav-badge-aprovacoes"
                              className="shrink-0 min-w-[18px] h-[18px] px-1 rounded-full bg-accent-yellow text-black text-[10px] font-bold grid place-items-center">
                              {pendingApprovals}
                            </span>
                          )}
                          {n.badge === "alerts" && unreadAlerts > 0 && (
                            <span data-testid="nav-badge-alertas"
                              className="shrink-0 min-w-[18px] h-[18px] px-1 rounded-full bg-accent-orange text-black text-[10px] font-bold grid place-items-center">
                              {unreadAlerts}
                            </span>
                          )}
                        </NavLink>
                      ))}
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            );
          })}
          <Link
            to="/cliente/demandar/peca"
            data-testid="cliente-nav-demandar"
            className="mt-4 w-full flex items-center justify-center gap-2 bg-gradient-to-r from-accent-orange to-accent-yellow hover:from-accent-yellow hover:to-accent-orange text-black font-bold px-3 py-3.5 rounded-full text-sm transition-all shadow-2xl shadow-accent-orange/40 hover:scale-[1.02]"
          >
            <Send className="w-4 h-4" /> DEMANDAR
          </Link>

          {hasPendingNps && (
            <motion.button
              onClick={() => setNpsOpen(true)}
              data-testid="cliente-nav-nps"
              initial={{ opacity: 0, y: -8 }}
              animate={{ opacity: [1, 0.55, 1] }}
              transition={{ opacity: { duration: 1.4, repeat: Infinity, ease: "easeInOut" } }}
              className="mt-2 w-full relative flex items-center justify-center gap-2 bg-accent-yellow text-black font-bold px-3 py-3 rounded-full text-[11px] transition-all shadow-2xl shadow-accent-yellow/50 border-2 border-accent-yellow"
            >
              <span className="absolute -top-1 -right-1 flex h-3 w-3">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-white opacity-90" />
                <span className="relative inline-flex rounded-full h-3 w-3 bg-white" />
              </span>
              <Bell className="w-3.5 h-3.5" /> RESPONDER PESQUISA
              {pendingNps.length > 1 && <span className="ml-1 bg-black text-accent-yellow text-[9px] rounded-full px-1.5 py-0.5">{pendingNps.length}</span>}
            </motion.button>
          )}
        </nav>
        <div className="p-3 border-t border-white/5">
          <div className="flex items-center gap-2 px-2 py-2">
            {user.picture ? (
              <img src={user.picture} alt="" className="w-8 h-8 rounded-full" />
            ) : (
              <div className="w-8 h-8 rounded-full bg-accent-orange text-black flex items-center justify-center text-xs font-bold">
                {(user.name || user.email || "?").slice(0, 1).toUpperCase()}
              </div>
            )}
            <div className="flex-1 min-w-0">
              <div className="truncate text-xs font-semibold" data-testid="sidebar-user-name">{user.name || user.email}</div>
              {user.company && <div className="text-[10px] text-accent-yellow truncate" data-testid="sidebar-user-company">{user.company}</div>}
              <div className="text-[10px] text-neutral-500 truncate">{user.email}</div>
            </div>
          </div>
          {account?.users?.length > 1 && (
            <div className="mt-1 px-2 pb-1" data-testid="sidebar-account-users">
              <div className="text-[9px] uppercase tracking-[0.16em] text-neutral-600 flex items-center gap-1">
                <Users className="w-2.5 h-2.5" /> Tem acesso a esta conta
              </div>
              <div className="text-[10px] text-neutral-400 leading-snug mt-0.5">
                {account.users.map((u) => u.name).join(", ")}
              </div>
            </div>
          )}
          <button onClick={logout} data-testid="cliente-logout" className="mt-2 w-full flex items-center justify-center gap-2 text-xs text-neutral-400 hover:text-white border border-white/10 hover:border-white/30 py-2 rounded-lg transition">
            <LogOut className="w-3 h-3" /> Sair
          </button>
        </div>
      </aside>

      {/* MOBILE HEADER */}
      <header className="lg:hidden sticky top-0 z-20 bg-black/90 backdrop-blur-md border-b border-white/5 px-4 py-3 flex items-center justify-between gap-2">
        <button onClick={() => setMobileOpen(true)} data-testid="cliente-mobile-menu" className="p-2"><Menu className="w-5 h-5" /></button>
        <Link to="/" className="font-display text-xl">places<span className="text-accent-orange">.</span></Link>
        <div className="flex items-center gap-1.5">
          {hasPendingNps && (
            <motion.button onClick={() => setNpsOpen(true)} animate={{ opacity: [1, 0.55, 1] }} transition={{ duration: 1.4, repeat: Infinity }} className="relative bg-accent-yellow text-black font-bold text-[10px] px-2.5 py-1.5 rounded-full">
              <span className="absolute -top-0.5 -right-0.5 flex h-2 w-2"><span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-white" /><span className="relative inline-flex rounded-full h-2 w-2 bg-white" /></span>
              NPS
            </motion.button>
          )}
          <Link to="/cliente/demandar/peca" className="bg-accent-orange text-black font-bold text-[11px] px-3 py-1.5 rounded-full">DEMANDAR</Link>
        </div>
      </header>

      <AnimatePresence>
        {mobileOpen && (
          <motion.div initial={{ x: -280 }} animate={{ x: 0 }} exit={{ x: -280 }} className="lg:hidden fixed inset-y-0 left-0 w-72 bg-black z-40 border-r border-white/5 p-4 overflow-y-auto">
            <div className="flex justify-between items-center mb-6">
              <div className="font-display text-2xl">places<span className="text-accent-orange">.</span></div>
              <button onClick={() => setMobileOpen(false)} data-testid="cliente-mobile-menu-close"><X className="w-5 h-5" /></button>
            </div>
            <nav className="space-y-1">
              {GROUPS.map((g) => (
                <div key={g.group} className="mb-2">
                  <button onClick={() => toggleGroup(g.group)} data-testid={`mobile-nav-group-${g.group.toLowerCase()}`}
                    className="w-full flex items-center gap-1.5 px-3 pb-1 text-[10px] uppercase tracking-[0.18em] font-bold text-neutral-600">
                    <ChevronDown className={`w-3 h-3 transition-transform ${collapsed[g.group] ? "-rotate-90" : ""}`} />
                    <span className="flex-1 text-left">{g.group}</span>
                  </button>
                  {!collapsed[g.group] && g.items.map((n) => (
                    <NavLink key={n.to} to={n.to} end={n.end} onClick={() => setMobileOpen(false)} data-testid={`mobile-${n.testid}`}
                      className={({ isActive }) => `flex items-center gap-2 rounded-lg ${g.compact ? "px-2.5 py-1.5 text-[11px]" : "px-3 py-3 text-sm"} ${isActive ? "bg-accent-orange text-black font-semibold" : "text-neutral-300"}`}>
                      <n.icon className={`${g.compact ? "w-3.5 h-3.5" : "w-4 h-4"} shrink-0`} />
                      <span className="flex-1 truncate whitespace-nowrap">{n.label}</span>
                      {n.badge === "publications" && unreadPubs > 0 && (
                        <span className="min-w-[18px] h-[18px] px-1 rounded-full bg-accent-yellow text-black text-[10px] font-bold grid place-items-center">{unreadPubs}</span>
                      )}
                      {n.badge === "approvals" && pendingApprovals > 0 && (
                        <span data-testid="mobile-nav-badge-aprovacoes"
                          className="min-w-[18px] h-[18px] px-1 rounded-full bg-accent-yellow text-black text-[10px] font-bold grid place-items-center">{pendingApprovals}</span>
                      )}
                    </NavLink>
                  ))}
                </div>
              ))}
            </nav>
            <button onClick={logout} className="mt-6 w-full flex items-center justify-center gap-2 text-xs text-neutral-400 border border-white/10 py-2 rounded-lg">
              <LogOut className="w-3 h-3" /> Sair
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* MAIN */}
      <main className="lg:ml-64 p-4 md:p-8 max-w-[1400px]">
        <Outlet />
      </main>


      {/* Floating Hector button */}
      <button
        onClick={() => setHectorOpen((s) => !s)}
        data-testid="hector-toggle"
        className="fixed bottom-6 right-6 z-50 w-14 h-14 rounded-full bg-gradient-to-br from-accent-orange to-accent-yellow shadow-2xl flex items-center justify-center hover:scale-110 transition-transform"
        aria-label="Abrir Hector"
      >
        <MessageCircleQuestion className="w-6 h-6 text-black" />
      </button>

      <AnimatePresence>
        {hectorOpen && <HectorBot onClose={() => setHectorOpen(false)} />}
      </AnimatePresence>

      <AnimatePresence>
      </AnimatePresence>

      <AnimatePresence>
        {npsOpen && (
          <NPSModal
            surveys={pendingNps}
            onClose={() => setNpsOpen(false)}
            onDone={loadNps}
          />
        )}
      </AnimatePresence>
    </div>
  );
}
