import {
  createContext,
  useContext,
  useEffect,
  useId,
  useRef,
  useState,
} from "react";
import type { PropsWithChildren, ReactNode } from "react";
import {
  AlertCircle,
  Check,
  ChevronDown,
  Copy,
  LoaderCircle,
  Search,
  X,
} from "lucide-react";
import { getApiErrorMessage } from "../../lib/api";
import {
  acknowledgeOperation,
  UncertainOperationError,
} from "../../lib/operationGuard";
import { Button } from "./Button";

export function StatusBadge({
  value,
  children,
}: {
  value?: string | null;
  children?: ReactNode;
}) {
  const state = value || "unknown";
  return (
    <span className={`status-badge status-${state}`}>
      <span aria-hidden="true" className="status-dot" />
      {children || state.replaceAll("_", " ").replace(/^./, c => c.toUpperCase())}
    </span>
  );
}

export function IconButton({
  label,
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { label: string }) {
  return (
    <button
      {...props}
      type="button"
      className={`icon-button ${props.className || ""}`}
      aria-label={label}
      data-tooltip={label}
    >
      {children}
    </button>
  );
}

export function SearchInput({
  label = "Search",
  ...props
}: React.InputHTMLAttributes<HTMLInputElement> & { label?: string }) {
  const id = useId();
  return (
    <div className="search-field">
      <Search size={17} aria-hidden="true" />
      <label className="sr-only" htmlFor={id}>
        {label}
      </label>
      <input
        {...props}
        id={id}
        type="search"
        placeholder={props.placeholder || label}
      />
    </div>
  );
}

export function Skeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="skeleton-group" role="status" aria-label="Loading content">
      {Array.from({ length: rows }, (_, i) => (
        <div
          className="skeleton"
          key={i}
          style={{ width: i % 3 === 2 ? "68%" : "100%" }}
        />
      ))}
    </div>
  );
}

export function Empty({
  title,
  description,
  icon,
  action,
}: {
  title: string;
  description: string;
  icon?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <div className="empty-icon" aria-hidden="true">
        {icon || <Search size={24} />}
      </div>
      <h2>{title}</h2>
      <p>{description}</p>
      {action}
    </div>
  );
}

export function Loading({
  children = "Working on it…",
}: {
  children?: ReactNode;
}) {
  return (
    <span className="loading-label" role="status">
      <LoaderCircle className="spin" size={17} aria-hidden="true" />
      {children}
    </span>
  );
}

export function ErrorState({
  error,
  retry,
  compact = false,
  uncertainKey,
  onAcknowledge,
}: {
  error: unknown;
  retry?: () => void;
  compact?: boolean;
  uncertainKey?: string | null;
  onAcknowledge?: () => void;
}) {
  const uncertain = error instanceof UncertainOperationError;
  const keyToAcknowledge = uncertain
    ? error.operationKey
    : uncertainKey || null;
  const [acknowledgedTarget, setAcknowledgedTarget] = useState<{
    error: unknown;
    key: string | null;
  } | null>(null);

  const acknowledged =
    !!acknowledgedTarget &&
    acknowledgedTarget.error === error &&
    acknowledgedTarget.key === keyToAcknowledge;
  const showAcknowledge = !!keyToAcknowledge && !acknowledged;

  return (
    <div className={`error-state ${compact ? "compact" : ""}`} role="alert">
      <AlertCircle size={18} aria-hidden="true" />
      <div>
        <strong>
          {uncertain || uncertainKey
            ? "Check the earlier request"
            : "Something needs your attention"}
        </strong>
        <p>{getApiErrorMessage(error)}</p>
        {showAcknowledge && (
          <Button
            variant="secondary"
            onClick={() => {
              acknowledgeOperation(keyToAcknowledge);
              setAcknowledgedTarget({ error, key: keyToAcknowledge });
              onAcknowledge?.();
            }}
          >
            I checked the status · allow a new attempt
          </Button>
        )}
        {acknowledged && (
          <p>A new attempt is now allowed. Submit again only if needed.</p>
        )}
        {retry && !uncertain && !uncertainKey && (
          <Button variant="secondary" onClick={retry}>
            Try loading again
          </Button>
        )}
      </div>
    </div>
  );
}

export function Dialog({
  open,
  onClose,
  title,
  children,
  drawer = false,
}: PropsWithChildren<{
  open: boolean;
  onClose: () => void;
  title: string;
  drawer?: boolean;
}>) {
  const ref = useRef<HTMLDialogElement>(null);
  const closeBtnRef = useRef<HTMLButtonElement>(null);
  const titleId = useId();
  const closeRef = useRef(onClose);
  const backdropPressed = useRef(false);

  useEffect(() => {
    closeRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    if (!open) return;
    const dialog = ref.current;
    const trigger = document.activeElement as HTMLElement | null;
    if (dialog) {
      if (typeof dialog.showModal === "function") {
        if (!dialog.open) dialog.showModal();
      } else {
        dialog.setAttribute("open", "");
      }
      if (!dialog.contains(document.activeElement)) {
        closeBtnRef.current?.focus();
      }
    }
    return () => {
      const hadFocusInside =
        !!dialog &&
        (dialog.contains(document.activeElement) ||
          document.activeElement === document.body ||
          document.activeElement === null);
      if (dialog) {
        if (typeof dialog.close === "function") {
          if (dialog.open) dialog.close();
        } else {
          dialog.removeAttribute("open");
        }
      }
      if (trigger && trigger.isConnected && hadFocusInside) {
        trigger.focus();
      }
    };
  }, [open]);

  if (!open) return null;

  return (
    <dialog
      ref={ref}
      className={drawer ? "dialog drawer" : "dialog"}
      aria-labelledby={titleId}
      onCancel={event => {
        event.preventDefault();
        closeRef.current();
      }}
      onKeyDown={event => {
        if (event.key === "Escape") {
          event.preventDefault();
          event.stopPropagation();
          closeRef.current();
        }
      }}
      onPointerDown={event => {
        backdropPressed.current = event.target === event.currentTarget;
      }}
      onClick={event => {
        if (backdropPressed.current && event.target === event.currentTarget) {
          closeRef.current();
        }
        backdropPressed.current = false;
      }}
    >
      <div className="dialog-inner">
        <header className="dialog-header">
          <h2 id={titleId}>{title}</h2>
          <button
            ref={closeBtnRef}
            type="button"
            className="icon-button"
            aria-label="Close dialog"
            data-tooltip="Close dialog"
            onClick={onClose}
          >
            <X size={20} aria-hidden="true" />
          </button>
        </header>
        {children}
      </div>
    </dialog>
  );
}

interface Toast {
  id: number;
  message: string;
}

const ToastContext = createContext<(message: string) => void>(() => undefined);

export function ToastProvider({ children }: PropsWithChildren) {
  const [items, setItems] = useState<Toast[]>([]);
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);

  useEffect(() => () => timers.current.forEach(clearTimeout), []);

  function toast(message: string) {
    const id = Date.now() + Math.random();
    setItems(previous => [...previous.slice(-2), { id, message }]);
    timers.current.push(
      setTimeout(
        () => setItems(previous => previous.filter(item => item.id !== id)),
        4000
      )
    );
  }

  return (
    <ToastContext.Provider value={toast}>
      {children}
      <div className="toast-stack" aria-live="polite">
        {items.map(item => (
          <div key={item.id} className="toast" role="status">
            <Check size={17} aria-hidden="true" />
            <span>{item.message}</span>
            <IconButton
              label="Dismiss notification"
              onClick={() =>
                setItems(previous =>
                  previous.filter(value => value.id !== item.id)
                )
              }
            >
              <X size={15} />
            </IconButton>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);

export function CopyButton({
  text,
  label = "Copy",
}: {
  text: string;
  label?: string;
}) {
  const toast = useToast();
  const [error, setError] = useState(false);

  return (
    <>
      <Button
        variant="secondary"
        onClick={() => {
          setError(false);
          if (!navigator.clipboard?.writeText) {
            setError(true);
            return;
          }
          void navigator.clipboard
            .writeText(text)
            .then(() => toast("Copied to clipboard"))
            .catch(() => setError(true));
        }}
      >
        <Copy size={15} aria-hidden="true" />
        {label}
      </Button>
      {error && (
        <span role="alert" className="small muted">
          Clipboard access unavailable. Select and copy the text.
        </span>
      )}
    </>
  );
}

export function MoreMenu({
  label = "More sections",
  children,
}: PropsWithChildren<{ label?: string }>) {
  const detailsRef = useRef<HTMLDetailsElement>(null);
  const summaryRef = useRef<HTMLElement>(null);

  useEffect(() => {
    function handleOutside(event: MouseEvent) {
      const details = detailsRef.current;
      if (details?.open && !details.contains(event.target as Node)) {
        details.open = false;
      }
    }
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  return (
    <details
      ref={detailsRef}
      className="more-menu"
      onKeyDown={event => {
        if (event.key === "Escape" && detailsRef.current?.open) {
          event.stopPropagation();
          detailsRef.current.open = false;
          summaryRef.current?.focus();
        }
      }}
    >
      <summary ref={summaryRef} aria-haspopup="menu">
        {label}
        <ChevronDown size={14} aria-hidden="true" />
      </summary>
      <div
        className="more-menu-content"
        role="menu"
        onClick={() => {
          if (detailsRef.current) detailsRef.current.open = false;
        }}
      >
        {children}
      </div>
    </details>
  );
}

export function useMediaQuery(query: string) {
  const [matches, setMatches] = useState(() =>
    typeof window !== "undefined" && typeof window.matchMedia === "function"
      ? window.matchMedia(query).matches
      : false
  );

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return;
    }
    const media = window.matchMedia(query);
    const update = () => setMatches(media.matches);
    update();
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, [query]);

  return matches;
}
