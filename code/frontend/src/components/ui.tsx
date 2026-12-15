import {
  createContext, useCallback, useContext, useEffect, useId, useRef, useState,
  type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes,
} from 'react';
import { createPortal } from 'react-dom';
import { IconAlert, IconCheck, IconInfo, IconX } from './icons';

export const cx = (...a: (string | false | null | undefined)[]) => a.filter(Boolean).join(' ');

/* ---------- Button ---------- */
type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'accent';
  size?: 'sm' | 'md';
  loading?: boolean;
};
export function Button({ variant = 'secondary', size = 'md', loading, disabled, className, children, ...rest }: BtnProps) {
  const v = {
    primary: 'bg-primary text-primary-ink border-transparent shadow-[0_1px_2px_rgb(0_0_0/.18),inset_0_1px_0_rgb(255_255_255/.12)] hover:bg-primary/85',
    secondary: 'bg-surface text-ink border-line-strong/80 hover:border-line-strong hover:bg-surface-2',
    ghost: 'bg-transparent text-ink border-transparent hover:bg-surface-3',
    danger: 'bg-surface text-bad border-bad/35 hover:bg-bad hover:text-primary-ink hover:border-bad',
    accent: 'bg-brand-soft text-brand border-brand/30 hover:border-brand/60 hover:bg-brand-soft/70',
  }[variant];
  return (
    <button
      type="button"
      {...rest}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cx('sf-btn inline-flex select-none [&>svg]:shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-full border font-medium disabled:cursor-not-allowed disabled:opacity-45 disabled:shadow-none', size === 'sm' ? 'min-h-8 px-3 text-[13px]' : 'min-h-9 px-4 text-sm', v, className)}
    >
      {loading && <span className="inline-block size-3.5 animate-spin rounded-full border-2 border-current border-t-transparent" aria-hidden />}
      {children}
    </button>
  );
}

/* ---------- Badge ---------- */
export function Badge({ tone = 'neutral', children, className }: { tone?: 'neutral' | 'ok' | 'bad' | 'warn' | 'info'; children: ReactNode; className?: string }) {
  const t = { neutral: 'bg-surface-2 text-muted border-line', ok: 'bg-ok-bg text-ok border-ok/25', bad: 'bg-bad-bg text-bad border-bad/25', warn: 'bg-warn-bg text-warn border-warn/25', info: 'bg-info-bg text-info border-info/25' }[tone];
  return <span className={cx('inline-flex max-w-full items-center gap-1 rounded-[11px] border px-2 py-px text-xs font-medium leading-5 sm:whitespace-nowrap', t, className)}>{children}</span>;
}

/* ---------- Form fields ---------- */
/** quiet: on wide screens the control looks like plain text until hovered or focused (dense editable rows). */
interface FieldShell { label: string; hint?: string; error?: string; quiet?: boolean }
function useFieldIds(id?: string) {
  const auto = useId();
  const fid = id ?? auto;
  return { fid, hintId: `${fid}-hint`, errId: `${fid}-err` };
}
const ctl = 'w-full rounded-lg border bg-surface px-3 min-h-9 text-sm text-ink shadow-[0_1px_2px_rgb(0_0_0/.04)] placeholder:text-faint transition-[border-color,box-shadow] duration-150 hover:border-line-strong focus-visible:border-brand focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-brand/20 disabled:opacity-60';
const QUIET = 'lg:min-h-8 lg:px-2 lg:text-[13px] lg:shadow-none lg:hover:bg-surface lg:focus-visible:bg-surface';
const quietBorder = (quiet?: boolean, error?: string) => (quiet ? cx(QUIET, error ? '' : 'lg:border-transparent lg:bg-transparent lg:hover:border-line') : '');
export function Input({ label, hint, error, id, className, quiet, ...rest }: FieldShell & InputHTMLAttributes<HTMLInputElement>) {
  const { fid, hintId, errId } = useFieldIds(id);
  return (
    <div className={className}>
      <label htmlFor={fid} className="mb-1 block text-[13px] font-medium text-ink">{label}{rest.required && <span aria-hidden className="text-bad"> *</span>}</label>
      <input id={fid} {...rest} aria-invalid={!!error || undefined} aria-describedby={[error && errId, hint && hintId].filter(Boolean).join(' ') || undefined} className={cx(ctl, error ? 'border-bad' : 'border-line', quietBorder(quiet, error))} />
      {hint && !error && <p id={hintId} className="mt-1 text-xs text-muted">{hint}</p>}
      {error && <p id={errId} role="alert" className="mt-1 text-xs text-bad">{error}</p>}
    </div>
  );
}
export function Select({ label, hint, error, id, className, children, quiet, ...rest }: FieldShell & SelectHTMLAttributes<HTMLSelectElement>) {
  const { fid, hintId, errId } = useFieldIds(id);
  return (
    <div className={className}>
      <label htmlFor={fid} className="mb-1 block text-[13px] font-medium text-ink">{label}</label>
      <select id={fid} {...rest} aria-invalid={!!error || undefined} aria-describedby={[error && errId, hint && hintId].filter(Boolean).join(' ') || undefined} className={cx(ctl, error ? 'border-bad' : 'border-line', quietBorder(quiet, error), quiet && 'disabled:lg:text-faint')}>{children}</select>
      {hint && !error && <p id={hintId} className="mt-1 text-xs text-muted">{hint}</p>}
      {error && <p id={errId} role="alert" className="mt-1 text-xs text-bad">{error}</p>}
    </div>
  );
}

/* ---------- Card, Skeleton ---------- */
export function Card({ children, className, as: Tag = 'section', ...rest }: { children: ReactNode; className?: string; as?: 'section' | 'div' | 'article' } & React.HTMLAttributes<HTMLElement>) {
  return <Tag {...rest} className={cx('sf-card', /(^|\s)p-\S+/.test(className ?? '') ? '' : 'p-4', className)}>{children}</Tag>;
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
    <div role="tablist" aria-label={label} className="flex w-fit max-w-full gap-1 overflow-x-auto rounded-full bg-surface-3/80 p-1">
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
          className={cx('whitespace-nowrap rounded-full px-3.5 py-1.5 text-[13px] font-medium transition-[background-color,color,box-shadow] duration-150', value === t.id ? 'bg-surface text-ink shadow-sf-sm' : 'text-muted hover:text-ink')}
        >{t.label}</button>
      ))}
    </div>
  );
}
export const TabPanel = ({ id, children }: { id: string; children: ReactNode }) => (
  <div role="tabpanel" id={`panel-${id}`} aria-labelledby={`tab-${id}`} tabIndex={0} className="pt-4">{children}</div>
);

/* ---------- Modal behaviour shared by Dialog and Drawer: focus in, trap Tab, Escape closes, focus back on close ---------- */
function useModal(ref: React.RefObject<HTMLDivElement | null>, open: boolean, onClose: () => void) {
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
  }, [open, onClose, ref]);
}

/* ---------- Dialog (modal, focus trap, Escape) ---------- */
export function Dialog({ open, onClose, title, children, footer, wide }: { open: boolean; onClose: () => void; title: string; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const titleId = useId();
  useModal(ref, open, onClose);
  if (!open) return null;
  return createPortal(
    <div className="sf-scrim fixed inset-0 z-50 grid place-items-center bg-[rgb(8_10_14/.48)] p-4 backdrop-blur-[2px]" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div ref={ref} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1} className={cx('sf-dialog max-h-[90vh] w-full overflow-y-auto rounded-[20px] bg-surface p-7 shadow-sf-lg', wide ? 'max-w-2xl' : 'max-w-md')}>
        <h2 id={titleId} className="sf-display mb-2 text-[28px] leading-tight">{title}</h2>
        <div className="text-sm text-muted">{children}</div>
        {footer && <div className="mt-6 flex flex-wrap justify-end gap-2">{footer}</div>}
      </div>
    </div>,
    document.body,
  );
}

/* ---------- Drawer: a modal panel that slides in from the right (70% of the screen on wide displays) ---------- */
export function Drawer({ open, onClose, title, description, toolbar, children }: { open: boolean; onClose: () => void; title: string; description?: ReactNode; toolbar?: ReactNode; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const titleId = useId();
  useModal(ref, open, onClose);
  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => { document.body.style.overflow = prev; };
  }, [open]);
  if (!open) return null;
  return createPortal(
    <div className="sf-scrim fixed inset-0 z-50 bg-[rgb(8_10_14/.42)] backdrop-blur-[2px]" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div ref={ref} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1}
        className="sf-drawer absolute inset-y-0 right-0 flex w-full flex-col bg-bg shadow-sf-lg outline-none sm:w-[min(70vw,72rem)] sm:min-w-[36rem] sm:rounded-l-[20px]">
        <header className="flex items-start gap-4 border-b border-line bg-surface px-5 py-4 sm:rounded-tl-[20px] sm:px-6">
          <div className="min-w-0 flex-1">
            <h2 id={titleId} className="sf-display text-[28px] leading-none">{title}</h2>
            {description && <div className="mt-1.5 text-[13px] text-muted">{description}</div>}
          </div>
          <button type="button" aria-label="Close" onClick={onClose} className="sf-btn grid size-9 flex-none place-items-center rounded-full text-muted hover:bg-surface-3 hover:text-ink"><IconX size={18} /></button>
        </header>
        {toolbar && <div className="border-b border-line bg-surface px-5 py-3 sm:px-6">{toolbar}</div>}
        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-5 py-5 sm:px-6">{children}</div>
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
      {open && <div id={id} role="dialog" aria-label={label} className="sf-pop absolute left-0 top-full z-30 mt-1.5 w-72 rounded-lg bg-surface p-3 text-left text-xs leading-relaxed shadow-sf-lg">{children}</div>}
    </span>
  );
}
export function Tooltip({ text, children, align = 'center' }: { text: string; children: ReactNode; align?: 'center' | 'end' }) {
  const [show, setShow] = useState(false);
  const id = useId();
  return (
    <span className="relative inline-flex" onMouseEnter={() => setShow(true)} onMouseLeave={() => setShow(false)} onFocus={() => setShow(true)} onBlur={() => setShow(false)} onKeyDown={(e) => e.key === 'Escape' && setShow(false)} aria-describedby={show ? id : undefined}>
      {children}
      {show && <span id={id} role="tooltip" className={cx('sf-tip pointer-events-none absolute bottom-full z-40 mb-1.5 w-max max-w-72 whitespace-normal', align === 'end' ? 'sf-tip-end right-0' : 'left-1/2 -translate-x-1/2', 'rounded-md bg-primary px-2 py-1 text-left text-xs font-normal leading-snug text-primary-ink shadow-sf-md')}>{text}</span>}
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
      <div aria-live="polite" aria-atomic="false" className="fixed bottom-4 right-4 z-[60] flex w-80 sm:bottom-24 max-w-[calc(100vw-2rem)] flex-col gap-2">
        {items.map((t) => (
          <div key={t.id} className="sf-toast flex items-start gap-2.5 rounded-lg bg-surface p-3 text-sm shadow-sf-lg">
            <span className={cx('mt-px grid size-5 flex-none place-items-center rounded-full', t.tone === 'success' ? 'bg-ok-bg text-ok' : t.tone === 'error' ? 'bg-bad-bg text-bad' : 'bg-info-bg text-info')}>{t.tone === 'success' ? <IconCheck size={12} /> : t.tone === 'error' ? <IconAlert size={12} /> : <IconInfo size={12} />}</span>
            <span className="flex-1 leading-snug">{t.text}</span>
            <button type="button" aria-label="Dismiss" onClick={() => setItems((x) => x.filter((i) => i.id !== t.id))} className="grid size-6 place-items-center rounded text-muted hover:bg-surface-2 hover:text-ink"><IconX size={14} /></button>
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
        <input id={id} type="checkbox" {...rest} className="size-4 rounded accent-[var(--brand)]" />
        <span>{label}</span>
      </label>
      {hint && <p className="ml-6 text-xs text-muted">{hint}</p>}
    </div>
  );
}

/* ---------- Stat strip: one ruled surface instead of a row of floating cards ---------- */
export interface StatItem { label: string; value: ReactNode; note?: ReactNode; tone?: 'ok' | 'bad' | 'warn' }
export function StatStrip({ items, label, className }: { items: StatItem[]; label: string; className?: string }) {
  const cols = { 2: 'sm:grid-cols-2', 3: 'sm:grid-cols-3', 4: 'sm:grid-cols-2 lg:grid-cols-4', 5: 'sm:grid-cols-3 lg:grid-cols-5', 6: 'sm:grid-cols-3 xl:grid-cols-6' }[items.length] ?? 'sm:grid-cols-4';
  return (
    <div role="group" aria-label={label} className={cx('sf-card grid grid-cols-2 overflow-hidden', cols, className)}>
      {items.map((it) => (
        <div key={it.label} className="relative px-4 py-3 sm:px-5 [box-shadow:-1px_0_0_var(--line),0_-1px_0_var(--line)]">
          <p className="sf-eyebrow">{it.label}</p>
          <p className={cx('sf-display mt-1.5 text-[32px] leading-[0.95] tabular-nums', it.tone === 'ok' ? 'text-ok' : it.tone === 'bad' ? 'text-bad' : it.tone === 'warn' ? 'text-warn' : 'text-ink')}>{it.value}</p>
          {it.note && <p className="mt-1 text-xs text-muted">{it.note}</p>}
        </div>
      ))}
    </div>
  );
}
