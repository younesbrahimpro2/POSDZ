"use client";

import {
  Activity, BarChart3, Boxes, Building2, Calculator, ChevronDown,
  CircleHelp, CreditCard, Globe2, LayoutDashboard, Menu, Package,
  Search, Settings, ShoppingCart, Truck, X, LogOut, type LucideIcon,
} from "lucide-react";
import { useEffect, useMemo, useState, useSyncExternalStore } from "react";
import { useAuth } from "@/features/auth/auth-provider";
import { ProductsPage } from "@/features/catalogue/products-page";
import { CashPage } from "@/features/cash/cash-page";
import { InventoryPage } from "@/features/inventory/inventory-page";
import { FinancePage } from "@/features/finance/finance-page";
import { PosPage } from "@/features/pos/pos-page";
import { SalesHistoryPage } from "@/features/sales/sales-history-page";
import { PurchasesPage } from "@/features/purchases/purchases-page";
import ar from "@/i18n/messages/ar.json";
import fr from "@/i18n/messages/fr.json";
import en from "@/i18n/messages/en.json";

type Locale = "ar" | "fr" | "en";
type ModuleKey = "overview" | "pos" | "cash" | "catalogue" | "inventory" | "purchases" | "sales" | "finance" | "reports" | "settings";
type MessageKey = keyof typeof ar;
type Dictionary = Record<MessageKey, string>;

const dictionaries: Record<Locale, Dictionary> = {
  ar: ar as Dictionary,
  fr: fr as Dictionary,
  en: en as Dictionary,
};

const navigation: Array<{ key: ModuleKey; label: MessageKey; icon: LucideIcon }> = [
  { key: "overview", label: "overview", icon: LayoutDashboard },
  { key: "pos", label: "pos", icon: ShoppingCart },
  { key: "cash", label: "cash", icon: CreditCard },
  { key: "catalogue", label: "catalogue", icon: Package },
  { key: "inventory", label: "inventory", icon: Boxes },
  { key: "purchases", label: "purchases", icon: Truck },
  { key: "sales", label: "sales", icon: Activity },
  { key: "finance", label: "finance", icon: Calculator },
  { key: "reports", label: "reports", icon: BarChart3 },
  { key: "settings", label: "settings", icon: Settings },
];

const localeLabels: Record<Locale, string> = {
  ar: "العربية",
  fr: "Français",
  en: "English",
};

const LOCALE_EVENT = "posdz:locale-change";

function subscribeToLocale(callback: () => void) {
  window.addEventListener(LOCALE_EVENT, callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener(LOCALE_EVENT, callback);
    window.removeEventListener("storage", callback);
  };
}

function getLocaleSnapshot(): Locale {
  const saved = window.localStorage.getItem("posdz.locale");
  return saved === "ar" || saved === "fr" || saved === "en" ? saved : "ar";
}

function getServerLocaleSnapshot(): Locale {
  return "ar";
}

export function WorkspacePage() {
  const locale = useSyncExternalStore(subscribeToLocale, getLocaleSnapshot, getServerLocaleSnapshot);
  const [activeModule, setActiveModule] = useState<ModuleKey>("overview");
  const [menuOpen, setMenuOpen] = useState(false);
  const [languageOpen, setLanguageOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const { user, logout } = useAuth();

  useEffect(() => {
    document.documentElement.lang = locale;
    document.documentElement.dir = locale === "ar" ? "rtl" : "ltr";
  }, [locale]);

  function changeLocale(value: Locale) {
    window.localStorage.setItem("posdz.locale", value);
    window.dispatchEvent(new Event(LOCALE_EVENT));
    setLanguageOpen(false);
  }

  const t = useMemo(() => (key: MessageKey) => dictionaries[locale][key], [locale]);
  const isOverview = activeModule === "overview";
  const ActiveIcon = navigation.find((item) => item.key === activeModule)?.icon ?? LayoutDashboard;

  function chooseModule(key: ModuleKey) {
    setActiveModule(key);
    setMenuOpen(false);
  }

  return (
    <div className="workspace" dir={locale === "ar" ? "rtl" : "ltr"}>
      <aside className={"sidebar" + (menuOpen ? " is-open" : "")} aria-label={t("workspace")}>
        <div className="brand-lockup">
          <div className="brand-mark" aria-hidden="true">SR</div>
          <div>
            <div className="brand-name">{t("brand")}</div>
            <span className="brand-caption">{t("brandCaption")}</span>
          </div>
          <button className="icon-button mobile-menu" onClick={() => setMenuOpen(false)} aria-label={t("help")} type="button">
            <X size={18} />
          </button>
        </div>

        <div className="nav-label">{t("workspace")}</div>
        <nav className="nav-list" aria-label={t("workspace")}>
          {navigation.slice(0, 2).map((item) => {
            const Icon = item.icon;
            return (
              <button key={item.key} className="nav-button"
                aria-current={activeModule === item.key ? "page" : undefined}
                onClick={() => chooseModule(item.key)} type="button">
                <Icon size={18} strokeWidth={1.8} /><span>{t(item.label)}</span>
              </button>
            );
          })}
        </nav>

        <div className="nav-label">{t("management")}</div>
        <nav className="nav-list" aria-label={t("management")}>
          {navigation.slice(2).map((item) => {
            const Icon = item.icon;
            return (
              <button key={item.key} className="nav-button"
                aria-current={activeModule === item.key ? "page" : undefined}
                onClick={() => chooseModule(item.key)} type="button">
                <Icon size={18} strokeWidth={1.8} /><span>{t(item.label)}</span>
              </button>
            );
          })}
        </nav>

        <div className="sidebar-bottom">
          <strong>{user?.full_name ?? t("accountSetup")}</strong>
          <span>{user?.organization_name ?? t("welcomeBody")}</span>
          <button className="nav-button logout-button" type="button" onClick={() => { void logout(); }}>
            <LogOut size={17} /><span>{t("logout" as MessageKey)}</span>
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <button className="icon-button mobile-menu" onClick={() => setMenuOpen(true)}
              aria-label={t("workspace")} aria-expanded={menuOpen} type="button">
              <Menu size={19} />
            </button>
            <div>
              <div className="topbar-title">{isOverview ? t("pageOverview") : t(activeModule as MessageKey)}</div>
              <div className="topbar-subtitle">{t("brandCaption")}</div>
            </div>
          </div>

          <div className="topbar-actions">
            <div style={{ position: "relative" }}>
              <button className="icon-button" onClick={() => setSearchOpen((value) => !value)}
                aria-label={t("search")} aria-expanded={searchOpen} type="button">
                <Search size={17} />
              </button>
              {searchOpen && (
                <div role="status" style={{
                  position: "absolute", insetInlineEnd: 0, top: 48, zIndex: 20,
                  width: "min(76vw,320px)", padding: 13, border: "1px solid var(--line)",
                  borderRadius: 14, background: "white", boxShadow: "var(--shadow-soft)",
                  color: "var(--muted)", fontSize: 12
                }}>
                  {t("searchComing")}
                </div>
              )}
            </div>
            <div style={{ position: "relative" }}>
              <button className="locale-button" onClick={() => setLanguageOpen((value) => !value)}
                aria-expanded={languageOpen} aria-label={t("language")} type="button">
                <Globe2 size={15} /><span>{localeLabels[locale]}</span><ChevronDown size={14} />
              </button>
              {languageOpen && (
                <div role="group" aria-label={t("language")} style={{
                  position: "absolute", insetInlineEnd: 0, top: 48, zIndex: 20,
                  minWidth: 145, padding: 5, border: "1px solid var(--line)",
                  borderRadius: 12, background: "white", boxShadow: "var(--shadow-soft)"
                }}>
                  {(["ar", "fr", "en"] as Locale[]).map((value) => (
                    <button key={value} type="button"
                      onClick={() => changeLocale(value)}
                      aria-pressed={locale === value}
                      style={{
                        display: "block", width: "100%", padding: "10px",
                        border: 0, borderRadius: 8,
                        background: locale === value ? "var(--mint)" : "transparent",
                        color: "var(--ink)", textAlign: "start", fontSize: 12
                      }}>
                      {localeLabels[value]}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="content">
          {isOverview ? (
            <>
              <div className="page-heading">
                <div>
                  <h1>{t("pageOverview")}</h1>
                  <p>{t("pageOverviewSub")}</p>
                </div>
                <button className="primary-button" onClick={() => chooseModule("pos")} type="button">
                  <ShoppingCart size={17} />{t("openPos")}
                </button>
              </div>

              <section className="welcome-panel" aria-labelledby="welcome-title">
                <div>
                  <h2 id="welcome-title">{t("welcomeTitle")}</h2>
                  <p>{t("welcomeBody")}</p>
                </div>
                <div className="welcome-mark" aria-hidden="true">
                  <Building2 size={48} strokeWidth={1.3} />
                </div>
              </section>

              <div className="section-heading">
                <h2>{t("management")}</h2>
                <span>{t("waitingForData")}</span>
              </div>

              <section className="kpi-grid" aria-label={t("management")}>
                {[
                  { title: "todaySales" as const, icon: CreditCard },
                  { title: "transactions" as const, icon: Activity },
                  { title: "productsCount" as const, icon: Package },
                  { title: "stockAlerts" as const, icon: Boxes },
                ].map((item) => {
                  const Icon = item.icon;
                  return (
                    <article className="kpi-card" key={item.title}>
                      <div className="kpi-top">
                        <span className="kpi-title">{t(item.title)}</span>
                        <span className="kpi-icon"><Icon size={18} /></span>
                      </div>
                      <div className="kpi-value" aria-label={t("waitingForData")}>—</div>
                      <div className="kpi-note">{t("waitingForData")}</div>
                    </article>
                  );
                })}
              </section>

              <div className="dashboard-grid">
                <section className="panel" aria-labelledby="sales-activity">
                  <div className="panel-header">
                    <div><h3 id="sales-activity">{t("salesActivity")}</h3><p>{t("salesActivitySub")}</p></div>
                    <BarChart3 size={18} color="var(--muted)" aria-hidden="true" />
                  </div>
                  <div className="empty-state">
                    <span className="empty-icon"><Activity size={21} /></span>
                    <h4>{t("noSalesTitle")}</h4>
                    <p>{t("noSalesBody")}</p>
                  </div>
                </section>

                <section className="panel" aria-labelledby="setup-title">
                  <div className="panel-header">
                    <div><h3 id="setup-title">{t("setupTitle")}</h3><p>{t("setupSubtitle")}</p></div>
                    <CircleHelp size={18} color="var(--muted)" aria-hidden="true" />
                  </div>
                  <div className="setup-list">
                    {[
                      { number: "01", title: "stepOne" as const, desc: "stepOneDesc" as const },
                      { number: "02", title: "stepTwo" as const, desc: "stepTwoDesc" as const },
                      { number: "03", title: "stepThree" as const, desc: "stepThreeDesc" as const },
                    ].map((step) => (
                      <div className="setup-item" key={step.number}>
                        <span className="setup-number">{step.number}</span>
                        <div><strong>{t(step.title)}</strong><span>{t(step.desc)}</span></div>
                      </div>
                    ))}
                  </div>
                </section>
              </div>
            </>
          ) : activeModule === "pos" ? (
            <PosPage locale={locale} />
          ) : activeModule === "cash" ? (
            <CashPage locale={locale} />
          ) : activeModule === "sales" ? (
            <SalesHistoryPage locale={locale} />
          ) : activeModule === "finance" ? (
            <FinancePage locale={locale} />
          ) : activeModule === "inventory" ? (
            <InventoryPage locale={locale} />
          ) : activeModule === "purchases" ? (
            <PurchasesPage locale={locale} />
          ) : activeModule === "catalogue" ? (
            <ProductsPage locale={locale} />
          ) : (
            <section className="module-placeholder">
              <div>
                <span className="empty-icon" style={{ width: 58, height: 58, margin: "0 auto" }}>
                  <ActiveIcon size={25} />
                </span>
                <h2>{t(activeModule as MessageKey)}</h2>
                <p>{t("moduleBuildingDesc")}</p>
                <div style={{ marginTop: 15, color: "var(--attention)", fontSize: 12, fontWeight: 700 }}>
                  {t("moduleBuilding")}
                </div>
                <button className="primary-button" style={{ marginTop: 20 }}
                  onClick={() => chooseModule("overview")} type="button">
                  <LayoutDashboard size={16} />{t("overview")}
                </button>
              </div>
            </section>
          )}
        </main>
      </div>
    </div>
  );
}
