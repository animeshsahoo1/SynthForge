import {
  createContext, useCallback, useContext, useEffect, useId, useRef, useState,
  type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes,
} from 'react';
import { createPortal } from 'react-dom';
import { IconAlert, IconCheck, IconInfo, IconX } from './icons';

export const cx = (...a: (string | false | null | undefined)[]) => a.filter(Boolean).join(' ');

/* ---------- Button ---------- */
type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
  size?: 'sm' | 'md';
  loading?: boolean;
};
export function Button({ variant = 'secondary', size = 'md', loading, disabled, className, children, ...rest }: BtnProps) {
  const v = {
    primary: 'bg-primary text-primary-ink border-primary hover:opacity-90',
    secondary: 'bg-surface text-ink border-line hover:bg-surface-2',
    ghost: 'bg-transparent text-ink border-transparent hover:bg-surface-2',
    danger: 'bg-bad text-white border-bad hover:opacity-90',
  }[variant];
  return (
    <button
      type="button"
      {...rest}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cx('inline-flex items-center justify-center gap-2 rounded-md border font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50', size === 'sm' ? 'min-h-8 px-2.5 text-[13px]' : 'min-h-10 px-4 text-sm', v, className)}
    >
      {loading && <span className="inline-block size-3.5 animate-spin rounded-full border-2 border-current border-t-transparent" aria-hidden />}
      {children}
    </button>
  );
}

/* ---------- Badge ---------- */
export function Badge({ tone = 'neutral', children, className }: { tone?: 'neutral' | 'ok' | 'bad' | 'warn' | 'info'; children: ReactNode; className?: string }) {
  const t = { neutral: 'bg-surface-2 text-ink border-line', ok: 'bg-ok-bg text-ok border-ok/30', bad: 'bg-bad-bg text-bad border-bad/30', warn: 'bg-warn-bg text-warn border-warn/30', info: 'bg-info-bg text-info border-info/30' }[tone];
  return <span className={cx('inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-xs font-medium', t, className)}>{children}</span>;
}

/* ---------- Form fields ---------- */
interface FieldShell { label: string; hint?: string; error?: string }
function useFieldIds(id?: string) {
  const auto = useId();
  const fid = id ?? auto;
  return { fid, hintId: `${fid}-hint`, errId: `${fid}-err` };
}
const ctl = 'w-full rounded-md border bg-surface px-3 min-h-10 text-sm text-ink placeholder:text-muted disabled:opacity-60';
export function Input({ label, hint, error, id, className, ...rest }: FieldShell & InputHTMLAttributes<HTMLInputElement>) {
  const { fid, hintId, errId } = useFieldIds(id);
  return (
    <div className={className}>
      <label htmlFor={fid} className="mb-1 block text-[13px] font-medium">{label}{rest.required && <span aria-hidden className="text-bad"> *</span>}</label>
      <input id={fid} {...rest} aria-invalid={!!error || undefined} aria-describedby={[error && errId, hint && hintId].filter(Boolean).join(' ') || undefined} className={cx(ctl, error ? 'border-bad' : 'border-line')} />
      {hint && !error && <p id={hintId} className="mt-1 text-xs text-muted">{hint}</p>}
      {error && <p id={errId} role="alert" className="mt-1 text-xs text-bad">{error}</p>}
    </div>
  );
}
export function Select({ label, hint, error, id, className, children, ...rest }: FieldShell & SelectHTMLAttributes<HTMLSelectElement>) {
  const { fid, hintId, errId } = useFieldIds(id);
  return (
    <div className={className}>
      <label htmlFor={fid} className="mb-1 block text-[13px] font-medium">{label}</label>
      <select id={fid} {...rest} aria-invalid={!!error || undefined} aria-describedby={[error && errId, hint && hintId].filter(Boolean).join(' ') || undefined} className={cx(ctl, error ? 'border-bad' : 'border-line')}>{children}</select>
      {hint && !error && <p id={hintId} className="mt-1 text-xs text-muted">{hint}</p>}
      {error && <p id={errId} role="alert" className="mt-1 text-xs text-bad">{error}</p>}
    </div>
  );
}

/* ---------- Card, Skeleton ---------- */
export function Card({ children, className, as: Tag = 'section', ...rest }: { children: ReactNode; className?: string; as?: 'section' | 'div' | 'article' } & React.HTMLAttributes<HTMLElement>) {
  return <Tag {...rest} className={cx('sf-glow rounded-xl border border-line bg-surface p-5', className)}>{children}</Tag>;
}
export function Skeleton({ className, label = 'Loading' }: { className?: string; label?: string }) {
  return <div role="status" aria-label={label} className={cx('sf-skeleton rounded-md', className ?? 'h-4 w-full')} />;
}

/* ---------- Tabs (roving tabindex, arrow keys) ---------- */
export function Tabs({ tabs, value, onChange, label }: { tabs: { id: string; label: ReactNode }[]; value: string; onChange: (id: string) => void; label: string }) {
  const refs = useRef<Record<string, HTMLButtonElement | null>>({});
  const move = (to: number) => {
    const t = tabs[(to + tabs.length) % tabs.length]!;
    onChange(t.id);
    refs.current[t.id]?.focus();
  };
  return (
    <div role="tablist" aria-label={label} className="flex gap-1 overflow-x-auto border-b border-line">
      {tabs.map((t, i) => (
        <button
          key={t.id} ref={(el) => { refs.current[t.id] = el; }} role="tab" id={`tab-${t.id}`} aria-selected={value === t.id}
          aria-controls={`panel-${t.id}`} tabIndex={value === t.id ? 0 : -1} onClick={() => onChange(t.id)}
          onKeyDown={(e) => {
            if (e.key === 'ArrowRight') { e.preventDefault(); move(i + 1); }
            else if (e.key === 'ArrowLeft') { e.preventDefault(); move(i - 1); }
            else if (e.key === 'Home') { e.preventDefault(); move(0); }
            else if (e.key === 'End') { e.preventDefault(); move(tabs.length - 1); }
          }}
          className={cx('whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium', value === t.id ? 'border-brand text-ink' : 'border-transparent text-muted hover:text-ink')}
        >{t.label}</button>
      ))}
    </div>
  );
}
export const TabPanel = ({ id, children }: { id: string; children: ReactNode }) => (
  <div role="tabpanel" id={`panel-${id}`} aria-labelledby={`tab-${id}`} tabIndex={0} className="pt-4">{children}</div>
);

/* ---------- Dialog (modal, focus trap, Escape) ---------- */
export function Dialog({ open, onClose, title, children, footer, wide }: { open: boolean; onClose: () => void; title: string; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const titleId = useId();
  useEffect(() => {
    if (!open) return;
    const prev = document.activeElement as HTMLElement | null;
    const focusables = () => ref.current?.querySelectorAll<HTMLElement>('button,[href],input,select,textarea,[tabindex]:not([tabindex="-1"])') ?? [];
    (focusables()[0] ?? ref.current)?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.stopPropagation(); onClose(); }
      if (e.key === 'Tab') {
        const f = Array.from(focusables());
        if (!f.length) return;
        const first = f[0]!; const last = f[f.length - 1]!;
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('keydown', onKey); prev?.focus(); };
  }, [open, onClose]);
  if (!open) return null;
  return createPortal(
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/50 p-4" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div ref={ref} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1} className={cx('max-h-[90vh] w-full overflow-y-auto rounded-lg border border-line bg-surface p-5 shadow-xl', wide ? 'max-w-2xl' : 'max-w-md')}>
        <h2 id={titleId} className="mb-2 text-lg font-semibold">{title}</h2>
        <div className="text-sm">{children}</div>
        {footer && <div className="mt-4 flex justify-end gap-2">{footer}</div>}
      </div>
    </div>,
    document.body,
  );
}

/* ---------- Popover (click/focus toggle) and Tooltip (hover/focus) ---------- */
export function Popover({ trigger, children, label }: { trigger: (p: { open: boolean; props: ButtonHTMLAttributes<HTMLButtonElement> }) => ReactNode; children: ReactNode; label: string }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const root = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => { if (!root.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false); };
    document.addEventListener('mousedown', away); document.addEventListener('keydown', esc);
    return () => { document.removeEventListener('mousedown', away); document.removeEventListener('keydown', esc); };
  }, [open]);
  return (
    <span ref={root} className="relative inline-block">
      {trigger({ open, props: { onClick: () => setOpen((o) => !o), 'aria-expanded': open, 'aria-controls': id, 'aria-haspopup': 'dialog' } })}
      {open && <div id={id} role="dialog" aria-label={label} className="absolute left-0 top-full z-30 mt-1 w-72 rounded-md border border-line bg-surface p-3 text-left text-xs shadow-lg">{children}</div>}
    </span>
  );
}
export function Tooltip({ text, children }: { text: string; children: ReactNode }) {
  const [show, setShow] = useState(false);
  const id = useId();
  return (
    <span className="relative inline-flex" onMouseEnter={() => setShow(true)} onMouseLeave={() => setShow(false)} onFocus={() => setShow(true)} onBlur={() => setShow(false)} onKeyDown={(e) => e.key === 'Escape' && setShow(false)} aria-describedby={show ? id : undefined}>
      {children}
      {show && <span id={id} role="tooltip" className="absolute bottom-full left-1/2 z-40 mb-1 w-max max-w-72 -translate-x-1/2 whitespace-normal rounded bg-primary px-2 py-1 text-left text-xs font-normal text-primary-ink shadow">{text}</span>}
    </span>
  );
}

/* ---------- Toasts (aria-live) ---------- */
interface ToastItem { id: number; tone: 'success' | 'error' | 'info'; text: string }
const ToastCtx = createContext<{ push: (t: Omit<ToastItem, 'id'>) => void } | null>(null);
export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const next = useRef(1);
  const push = useCallback((t: Omit<ToastItem, 'id'>) => {
    const id = next.current++;
    setItems((x) => [...x, { ...t, id }]);
    setTimeout(() => setItems((x) => x.filter((i) => i.id !== id)), 5000);
  }, []);
  return (
    <ToastCtx.Provider value={{ push }}>
      {children}
      <div aria-live="polite" aria-atomic="false" className="fixed bottom-4 right-4 z-[60] flex w-80 max-w-[calc(100vw-2rem)] flex-col gap-2">
        {items.map((t) => (
          <div key={t.id} className={cx('flex items-start gap-2 rounded-md border bg-surface p-3 text-sm shadow-lg', t.tone === 'success' ? 'border-ok' : t.tone === 'error' ? 'border-bad' : 'border-line')}>
            <span className={t.tone === 'success' ? 'text-ok' : t.tone === 'error' ? 'text-bad' : 'text-info'}>{t.tone === 'success' ? <IconCheck /> : t.tone === 'error' ? <IconAlert /> : <IconInfo />}</span>
            <span className="flex-1">{t.text}</span>
            <button type="button" aria-label="Dismiss" onClick={() => setItems((x) => x.filter((i) => i.id !== t.id))} className="text-muted hover:text-ink"><IconX size={14} /></button>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}
export function useToast() {
  const c = useContext(ToastCtx);
  if (!c) throw new Error('useToast must be used inside <ToastProvider>');
  return c;
}

/* ---------- Checkbox ---------- */
export function Checkbox({ label, hint, className, ...rest }: { label: string; hint?: string } & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <div className={className}>
      <label htmlFor={id} className="flex min-h-8 cursor-pointer items-center gap-2 text-sm">
        <input id={id} type="checkbox" {...rest} className="size-4 accent-[var(--primary)]" />
        <span>{label}</span>
      </label>
      {hint && <p className="ml-6 text-xs text-muted">{hint}</p>}
    </div>
  );
}
