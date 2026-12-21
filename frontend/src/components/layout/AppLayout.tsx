import { useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  Home,
  Menu,
  MessageSquareText,
  Plus,
  Search,
  Settings2,
  Video,
} from "lucide-react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import {
  ApiStatusProvider,
  useApiStatus,
} from "../../providers/ApiStatusProvider";
import { WorkspaceProvider } from "../../providers/WorkspaceProvider";
import { Logo } from "../brand/Logo";
import { Dialog, IconButton } from "../ui/Primitives";

const groups = [
  {
    title: "WORKSPACE",
    links: [
      { to: "/", label: "Overview", icon: Home },
      { to: "/meetings", label: "Meetings", icon: Video },
      { to: "/meetings/new", label: "New meeting", icon: Plus },
    ],
  },
  {
    title: "INTELLIGENCE",
    links: [
      { to: "/assistant", label: "Ask Z-Meet", icon: MessageSquareText },
      { to: "/search", label: "Search meetings", icon: Search },
    ],
  },
];

function SidebarContent({
  collapsed = false,
  onNavigate,
}: {
  collapsed?: boolean;
  onNavigate?: () => void;
}) {
  const { status } = useApiStatus();
  const statusLabel =
    status === "online"
      ? "Local workspace connected"
      : status === "checking"
        ? "Checking connection…"
        : "Backend offline";

  return (
    <>
      <div className="sidebar-brand">
        <Logo compact={collapsed} />
      </div>
      <nav className="workspace-nav" aria-label="Workspace">
        {groups.map(group => (
          <div className="nav-group" key={group.title}>
            <span className="nav-group-label">{group.title}</span>
            {group.links.map(({ to, label, icon: Icon }) => (
              <NavLink
                end
                key={to}
                to={to}
                onClick={onNavigate}
                aria-label={collapsed ? label : undefined}
                data-tooltip={collapsed ? label : undefined}
                className={({ isActive }) =>
                  `workspace-link ${isActive ? "active" : ""}`
                }
              >
                <Icon size={18} strokeWidth={1.7} aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <div className="sidebar-bottom">
        {!collapsed && (
          <div className="sidebar-note">
            <span className="eyebrow">LESS NOISE. MORE MEANING.</span>
            <p>
              A little clarity goes
              <br />a long way.
            </p>
            <Link to="/sample" onClick={onNavigate}>
              Explore a sample <ArrowUpRight size={13} aria-hidden="true" />
            </Link>
          </div>
        )}
        <NavLink
          className={({ isActive }) =>
            `workspace-link ${isActive ? "active" : ""}`
          }
          to="/settings"
          aria-label={collapsed ? "Settings" : undefined}
          data-tooltip={collapsed ? "Settings" : undefined}
          onClick={onNavigate}
        >
          <Settings2 size={18} strokeWidth={1.7} aria-hidden="true" />
          <span>Settings</span>
        </NavLink>
        <Link
          className="workspace-link"
          to="/welcome"
          data-tooltip={collapsed ? "About Z-Meet" : undefined}
          aria-label={collapsed ? "About Z-Meet" : undefined}
          onClick={onNavigate}
        >
          <CircleHelp size={18} strokeWidth={1.7} aria-hidden="true" />
          <span>About Z-Meet</span>
        </Link>
        <div
          className="workspace-connection"
          data-tooltip={collapsed ? statusLabel : undefined}
          aria-label={collapsed ? statusLabel : undefined}
        >
          <span className={`connection-dot ${status}`} aria-hidden="true" />
          {!collapsed && <span>{statusLabel}</span>}
        </div>
      </div>
    </>
  );
}

const pageNames: Record<string, string> = {
  "/": "Overview",
  "/workspace": "Overview",
  "/meetings": "Meetings",
  "/meetings/new": "New meeting",
  "/assistant": "Ask Z-Meet",
  "/search": "Search meetings",
  "/settings": "Settings",
  "/requirements": "Requirements",
  "/action-items": "Action items",
  "/decisions": "Decisions",
};

function WorkspaceShell() {
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return localStorage.getItem("z-meet-sidebar-collapsed") === "true";
    } catch {
      return false;
    }
  });
  const [mobile, setMobile] = useState(false);
  const location = useLocation();
  const main = useRef<HTMLElement>(null);
  const previousPath = useRef(location.pathname);
  const title =
    pageNames[location.pathname] ||
    (location.pathname.startsWith("/meetings/") ? "Meeting brief" : "Workspace");

  useEffect(() => {
    try {
      localStorage.setItem("z-meet-sidebar-collapsed", String(collapsed));
    } catch {
      /* Optional browser preference. */
    }
  }, [collapsed]);

  useEffect(() => {
    document.title = `${title} — Z-Meet`;
    if (previousPath.current !== location.pathname) {
      previousPath.current = location.pathname;
      main.current?.focus({ preventScroll: true });
      try {
        window.scrollTo?.({ top: 0, behavior: "instant" as ScrollBehavior });
      } catch {
        /* Safe fallback for test environments. */
      }
    }
  }, [location.pathname, title]);

  return (
    <div
      className={`workspace-shell ${collapsed ? "sidebar-collapsed" : ""}`}
    >
      <a href="#workspace-main" className="skip-link">
        Skip to content
      </a>
      <aside className="desktop-sidebar" aria-label="Workspace sidebar">
        <SidebarContent collapsed={collapsed} />
        <button
          type="button"
          className="sidebar-collapse"
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-expanded={!collapsed}
          onClick={() => setCollapsed(value => !value)}
        >
          {collapsed ? (
            <ChevronRight size={14} aria-hidden="true" />
          ) : (
            <ChevronLeft size={14} aria-hidden="true" />
          )}
        </button>
      </aside>
      <Dialog drawer open={mobile} title="Your workspace" onClose={() => setMobile(false)}>
        <div className="mobile-workspace-nav">
          <SidebarContent onNavigate={() => setMobile(false)} />
        </div>
      </Dialog>
      <div className="workspace-content">
        <header className="workspace-header">
          <IconButton
            className="mobile-nav-toggle"
            label="Open workspace navigation"
            aria-expanded={mobile}
            onClick={() => setMobile(true)}
          >
            <Menu size={21} aria-hidden="true" />
          </IconButton>
          <div className="breadcrumbs">
            <Link to="/">Workspace</Link>
            <ChevronRight size={13} aria-hidden="true" />
            {location.pathname.startsWith("/meetings/") &&
              location.pathname !== "/meetings/new" && (
                <>
                  <Link to="/meetings">Meetings</Link>
                  <ChevronRight size={13} aria-hidden="true" />
                </>
              )}
            <span aria-current="page">{title}</span>
          </div>
          <div className="header-actions">
            <Link className="header-sample-link" to="/sample">
              <BookOpen size={15} aria-hidden="true" />
              Sample report
            </Link>
            <Link to="/meetings/new" className="btn btn-primary btn-small">
              <Plus size={15} aria-hidden="true" />
              New meeting
            </Link>
          </div>
        </header>
        {import.meta.env.VITE_QA_MODE === "true" && (
          <div className="qa-notice" role="status">
            Local QA · fictional fixtures · no live provider calls
          </div>
        )}
        <main
          id="workspace-main"
          ref={main}
          tabIndex={-1}
          className={`workspace-main ${
            location.pathname === "/assistant" ? "assistant-main" : ""
          }`}
        >
          <Outlet />
        </main>
        <footer className="workspace-footer">
          <span>Every conversation. Clear intelligence.</span>
          <Link to="/welcome">
            Z-Meet <ArrowUpRight size={12} aria-hidden="true" />
          </Link>
        </footer>
      </div>
    </div>
  );
}

export function AppLayout() {
  return (
    <ApiStatusProvider>
      <WorkspaceProvider>
        <WorkspaceShell />
      </WorkspaceProvider>
    </ApiStatusProvider>
  );
}
