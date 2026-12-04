import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  Activity,
  Calendar,
  ChevronDown,
  Eye,
  FileText,
  Globe,
  HeartPulse,
  Home,
  LayoutDashboard,
  Menu,
  Mic,
  PanelLeftClose,
  PanelLeftOpen,
  Pill,
  Settings,
  ShieldCheck,
  Upload,
  Users,
  X,
} from 'lucide-react';
import { LANGUAGES, useCare } from '../context/CareContext';
import { LanguageCode } from '../types/carebridge';

const NAV_ITEMS = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/upload', label: 'Upload Summary', icon: Upload },
  { to: '/processing', label: 'Processing', icon: Activity },
  { to: '/verification', label: 'Fidelity Check', icon: ShieldCheck },
  { to: '/care-plan', label: 'Care Plan', icon: FileText },
  { to: '/medications', label: 'Medicines', icon: Pill },
  { to: '/recovery', label: 'Timeline', icon: Calendar },
  { to: '/voice', label: 'Voice Help', icon: Mic },
  { to: '/family', label: 'Family Mode', icon: Users },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const {
    activeBundle,
    language,
    setLanguage,
    translating,
    elderlyMode,
    setElderlyMode,
    highContrast,
    setHighContrast,
    user,
    logout,
  } = useCare();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(() => {
    return localStorage.getItem('carebridge_sidebar_collapsed') === 'true';
  });

  useEffect(() => {
    localStorage.setItem('carebridge_sidebar_collapsed', String(sidebarCollapsed));
  }, [sidebarCollapsed]);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!mobileOpen) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMobileOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('keydown', onKey);
    };
  }, [mobileOpen]);

  return (
    <div className="min-h-screen flex flex-col bg-white text-navy-900">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:px-4 focus:py-3 focus:rounded-xl focus:bg-navy-900 focus:text-white focus:font-bold"
      >
        Skip to main content
      </a>

      {activeBundle?.care_plan.is_demo && (
        <div className="bg-skycare-50 border-b border-skycare-200 px-3 sm:px-6 py-1.5 text-center text-xs font-semibold text-navy-900 break-words no-print">
          DEMO MODE — SIMULATED SYNTHETIC PATIENT RECORD ({activeBundle.patient.full_name}). Not real clinical data.
        </div>
      )}

      {/* Top Application Header (~72px) */}
      <header className="sticky top-0 z-40 bg-white border-b border-slate-200 no-print">
        <div className="w-full max-w-[1600px] mx-auto px-2.5 sm:px-5 lg:px-6 min-h-[72px] py-2 flex items-center justify-between gap-2 sm:gap-4">
          {/* Left: Mobile Menu + Brand + Tagline */}
          <div className="flex items-center gap-2 sm:gap-3 min-w-0">
            <button
              type="button"
              aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
              aria-expanded={mobileOpen}
              aria-controls="mobile-nav-drawer"
              onClick={() => setMobileOpen(!mobileOpen)}
              className="md:hidden min-h-[40px] min-w-[40px] inline-flex items-center justify-center rounded-xl border border-slate-200 bg-white text-navy-900 hover:bg-slate-50 transition-colors shrink-0"
            >
              {mobileOpen ? <X className="w-5 h-5" aria-hidden="true" /> : <Menu className="w-5 h-5" aria-hidden="true" />}
            </button>

            <Link to="/" className="flex items-center gap-2 sm:gap-3 min-w-0 rounded-xl">
              <div className="w-8 h-8 sm:w-10 sm:h-10 rounded-xl bg-tealcare-600 text-white flex items-center justify-center shrink-0">
                <HeartPulse className="w-4 h-4 sm:w-5 sm:h-5" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <div className="font-extrabold text-[13px] sm:text-base lg:text-lg leading-tight tracking-tight text-navy-900 whitespace-nowrap">
                  CAREBRIDGE AI
                </div>
                <div className="text-[11px] font-medium text-tealcare-700 hidden lg:block leading-tight">
                  From Medical Instructions to Everyday Understanding
                </div>
              </div>
            </Link>
          </div>

          {/* Right: Language Selector + Accessibility + Auth */}
          <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
            <div className="relative flex items-center gap-1.5 bg-skycare-50 border border-skycare-200 rounded-xl px-2.5 sm:px-3 min-h-[40px] focus-within:ring-2 focus-within:ring-tealcare-600">
              <Globe className="w-4 h-4 text-tealcare-700 shrink-0" aria-hidden="true" />
              <span className="sm:hidden text-xs font-bold uppercase text-navy-900 select-none">
                {language}
              </span>
              <ChevronDown className="w-3.5 h-3.5 text-navy-700 sm:hidden shrink-0" aria-hidden="true" />
              <select
                aria-label="Select preferred language"
                value={language}
                disabled={translating}
                onChange={(e) => setLanguage(e.target.value as LanguageCode)}
                className="absolute inset-0 w-full h-full opacity-0 sm:static sm:w-auto sm:h-auto sm:opacity-100 sm:max-w-[140px] lg:max-w-none bg-transparent text-xs lg:text-sm font-semibold text-navy-900 focus:outline-none cursor-pointer"
              >
                {LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.native} ({l.name})
                  </option>
                ))}
              </select>
            </div>

            <button
              type="button"
              aria-pressed={elderlyMode}
              aria-label="Toggle large readable text mode"
              onClick={() => setElderlyMode(!elderlyMode)}
              className={`hidden md:inline-flex items-center gap-1.5 px-2.5 lg:px-3.5 min-h-[40px] rounded-xl text-xs lg:text-sm font-semibold border transition-colors whitespace-nowrap ${
                elderlyMode
                  ? 'bg-tealcare-600 text-white border-tealcare-600'
                  : 'bg-white text-navy-800 border-slate-200 hover:bg-slate-50 hover:border-slate-300'
              }`}
            >
              <Activity className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>{elderlyMode ? 'Large Text: ON' : 'Large Text'}</span>
            </button>

            <button
              type="button"
              aria-pressed={highContrast}
              aria-label="Toggle high-contrast mode"
              onClick={() => setHighContrast(!highContrast)}
              className={`hidden md:inline-flex items-center gap-1.5 px-2.5 lg:px-3.5 min-h-[40px] rounded-xl text-xs lg:text-sm font-semibold border transition-colors whitespace-nowrap ${
                highContrast
                  ? 'bg-navy-900 text-white border-navy-900'
                  : 'bg-white text-navy-800 border-slate-200 hover:bg-slate-50 hover:border-slate-300'
              }`}
            >
              <Eye className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>{highContrast ? 'Contrast: ON' : 'High Contrast'}</span>
            </button>

            {user ? (
              <button
                type="button"
                onClick={logout}
                className="hidden sm:inline-flex items-center px-3 lg:px-3.5 min-h-[40px] rounded-xl text-xs lg:text-sm font-semibold border border-slate-200 bg-white text-navy-900 hover:bg-slate-50 transition-colors whitespace-nowrap"
              >
                Sign Out ({user.full_name.split(' ')[0]})
              </button>
            ) : (
              <Link
                to="/login"
                className="hidden sm:inline-flex items-center px-3.5 lg:px-4 min-h-[40px] rounded-xl text-xs lg:text-sm font-semibold bg-navy-900 text-white hover:bg-navy-800 transition-colors whitespace-nowrap"
              >
                Sign In
              </Link>
            )}
          </div>
        </div>
      </header>

      {/* Mobile Slide-Out Navigation Drawer (< 768px) */}
      <div
        id="mobile-nav-drawer"
        className={`fixed inset-0 z-50 md:hidden flex no-print transition-opacity duration-200 ${
          mobileOpen ? 'opacity-100 pointer-events-auto' : 'opacity-0 pointer-events-none'
        }`}
        role="dialog"
        aria-modal="true"
        aria-hidden={!mobileOpen}
        aria-label="Mobile navigation menu"
      >
        <div
          className="fixed inset-0 bg-slate-900/50"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
        <aside
          className={`relative w-[280px] max-w-[85vw] bg-white h-full border-r border-slate-200 shadow-lg flex flex-col overflow-y-auto transition-transform duration-200 ease-out ${
            mobileOpen ? 'translate-x-0' : '-translate-x-full'
          }`}
        >
          <div className="flex items-center justify-between px-4 min-h-[64px] border-b border-slate-200 shrink-0">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-9 h-9 rounded-xl bg-tealcare-600 text-white flex items-center justify-center shrink-0">
                <HeartPulse className="w-5 h-5" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <div className="font-extrabold text-sm text-navy-900 leading-tight">CAREBRIDGE AI</div>
                <div className="text-[11px] font-medium text-tealcare-700 leading-tight">Patient Recovery</div>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation menu"
              className="min-h-[40px] min-w-[40px] inline-flex items-center justify-center rounded-xl border border-slate-200 text-navy-900 hover:bg-slate-50 transition-colors shrink-0"
            >
              <X className="w-5 h-5" aria-hidden="true" />
            </button>
          </div>

          <nav aria-label="Mobile navigation links" className="flex-1 px-3 py-2 space-y-0.5">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => {
              const active = location.pathname === to;
              return (
                <Link
                  key={to}
                  to={to}
                  aria-current={active ? 'page' : undefined}
                  onClick={() => setMobileOpen(false)}
                  className={`flex items-center gap-3 px-3.5 py-2 min-h-[40px] rounded-xl text-sm font-semibold transition-colors ${
                    active
                      ? 'bg-tealcare-600 text-white'
                      : 'text-navy-800 hover:bg-tealcare-50/70 hover:text-tealcare-800'
                  }`}
                >
                  <Icon className="w-[18px] h-[18px] shrink-0" aria-hidden="true" />
                  <span>{label}</span>
                </Link>
              );
            })}
          </nav>

          <div className="p-3 border-t border-slate-200 space-y-2 bg-white">
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                aria-pressed={elderlyMode}
                onClick={() => setElderlyMode(!elderlyMode)}
                className={`min-h-[40px] px-2.5 rounded-xl border text-xs font-bold flex items-center justify-center gap-1.5 transition-colors ${
                  elderlyMode
                    ? 'bg-tealcare-600 text-white border-tealcare-600'
                    : 'border-slate-200 bg-white text-navy-800 hover:bg-slate-50'
                }`}
              >
                <Activity className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span>{elderlyMode ? 'Large: ON' : 'Large Text'}</span>
              </button>
              <button
                type="button"
                aria-pressed={highContrast}
                onClick={() => setHighContrast(!highContrast)}
                className={`min-h-[40px] px-2.5 rounded-xl border text-xs font-bold flex items-center justify-center gap-1.5 transition-colors ${
                  highContrast
                    ? 'bg-navy-900 text-white border-navy-900'
                    : 'border-slate-200 bg-white text-navy-800 hover:bg-slate-50'
                }`}
              >
                <Eye className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span>{highContrast ? 'Contrast: ON' : 'Contrast'}</span>
              </button>
            </div>
            {user ? (
              <button
                type="button"
                onClick={() => {
                  logout();
                  setMobileOpen(false);
                }}
                className="w-full min-h-[40px] px-4 rounded-xl border border-slate-200 bg-white text-sm font-bold text-navy-900 hover:bg-slate-50 transition-colors"
              >
                Sign Out ({user.full_name.split(' ')[0]})
              </button>
            ) : (
              <Link
                to="/login"
                onClick={() => setMobileOpen(false)}
                className="w-full min-h-[40px] flex items-center justify-center px-4 rounded-xl bg-navy-900 text-white text-sm font-bold hover:bg-navy-800 transition-colors"
              >
                Sign In / Register
              </Link>
            )}
          </div>
        </aside>
      </div>

      {/* Main Body Shell: Desktop Sidebar (>= 768px) + Page Content */}
      <div className="flex-1 w-full max-w-[1600px] mx-auto flex min-w-0">
        <aside
          aria-label="Primary sidebar navigation"
          className={`hidden md:flex shrink-0 flex-col border-r border-slate-200 bg-white transition-[width] duration-200 ease-out no-print ${
            sidebarCollapsed ? 'w-[72px]' : 'w-[250px]'
          }`}
        >
          <div
            className={`sticky top-[72px] p-3 space-y-3 ${
              sidebarCollapsed ? 'overflow-visible' : 'max-h-[calc(100vh-72px)] overflow-y-auto'
            }`}
          >
            {/* Sidebar Header & Collapse Toggle */}
            <div className={`flex items-center ${sidebarCollapsed ? 'justify-center' : 'justify-between px-1'}`}>
              {!sidebarCollapsed && (
                <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                  Navigation
                </span>
              )}
              <button
                type="button"
                onClick={() => setSidebarCollapsed((prev) => !prev)}
                aria-label={sidebarCollapsed ? 'Expand sidebar navigation' : 'Collapse sidebar navigation'}
                aria-expanded={!sidebarCollapsed}
                title={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
                className="w-9 h-9 inline-flex items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 hover:text-tealcare-700 hover:border-tealcare-300 hover:bg-tealcare-50/50 transition-colors"
              >
                {sidebarCollapsed ? (
                  <PanelLeftOpen className="w-4 h-4" aria-hidden="true" />
                ) : (
                  <PanelLeftClose className="w-4 h-4" aria-hidden="true" />
                )}
              </button>
            </div>

            {/* Navigation Links */}
            <nav aria-label="Sidebar navigation links" className="space-y-1">
              {NAV_ITEMS.map(({ to, label, icon: Icon }) => {
                const active = location.pathname === to;
                return (
                  <div key={to} className="relative group">
                    <Link
                      to={to}
                      title={sidebarCollapsed ? label : undefined}
                      aria-label={label}
                      aria-current={active ? 'page' : undefined}
                      className={`flex items-center rounded-xl text-sm font-semibold transition-colors min-h-[42px] ${
                        sidebarCollapsed ? 'justify-center px-0 w-11 mx-auto' : 'gap-3 px-3 py-2'
                      } ${
                        active
                          ? 'bg-tealcare-600 text-white'
                          : 'text-navy-700 hover:bg-tealcare-50/70 hover:text-tealcare-800'
                      }`}
                    >
                      <Icon className="w-[18px] h-[18px] shrink-0" aria-hidden="true" />
                      {!sidebarCollapsed && <span className="leading-snug">{label}</span>}
                    </Link>

                    {sidebarCollapsed && (
                      <span
                        role="tooltip"
                        className="pointer-events-none opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 transition-opacity duration-150 absolute left-full top-1/2 -translate-y-1/2 ml-2.5 z-50 whitespace-nowrap rounded-lg bg-navy-900 px-2.5 py-1.5 text-xs font-semibold text-white shadow-md"
                      >
                        {label}
                      </span>
                    )}
                  </div>
                );
              })}
            </nav>
          </div>
        </aside>

        {/* Main Content Area */}
        <main id="main-content" tabIndex={-1} className="flex-1 min-w-0 px-3 sm:px-6 lg:px-8 py-5 sm:py-8">
          <div className="max-w-6xl mx-auto min-w-0">{children}</div>
        </main>
      </div>

      {/* Safety Disclaimer Footer */}
      <footer className="border-t border-slate-200 bg-skycare-50/70 py-5 px-4 sm:px-6 no-print">
        <div className="max-w-[1600px] mx-auto flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 text-xs sm:text-sm text-navy-700">
          <p className="font-medium">
            <strong>Medical Safety Notice:</strong> CAREBRIDGE AI helps you understand your hospital discharge summary in
            plain language. It does not diagnose, prescribe, or replace your doctor, nurse, or pharmacist.
          </p>
          <div className="flex items-center gap-3 shrink-0 font-semibold text-tealcare-700">
            <Link to="/verification" className="hover:underline">
              Fidelity Engine
            </Link>
            <span>•</span>
            <Link to="/settings" className="hover:underline">
              Accessibility
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
};
