import type { SVGProps } from 'react';
import type { RecordClass } from '@/lib/classes';

type P = SVGProps<SVGSVGElement> & { size?: number };
const base = (size = 16): SVGProps<SVGSVGElement> => ({
  width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor',
  strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true, focusable: false,
});
const mk = (d: React.ReactNode) => ({ size, ...rest }: P) => <svg {...base(size)} {...rest}>{d}</svg>;

export const IconCheck = mk(<path d="M20 6 9 17l-5-5" />);
export const IconSearch = mk(<><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></>);
export const IconBook = mk(<><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z" /><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5" /><path d="M8 7h8M8 11h6" /></>);
export const IconX = mk(<path d="M18 6 6 18M6 6l12 12" />);
export const IconAlert = mk(<><path d="M12 3 2 21h20L12 3Z" /><path d="M12 10v5M12 18h.01" /></>);
export const IconInfo = mk(<><circle cx="12" cy="12" r="9" /><path d="M12 11v6M12 7.5h.01" /></>);
export const IconSun = mk(<><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>);
export const IconMoon = mk(<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z" />);
export const IconUpload = mk(<><path d="M12 16V4M7 9l5-5 5 5" /><path d="M4 20h16" /></>);
export const IconDownload = mk(<><path d="M12 4v12M7 11l5 5 5-5" /><path d="M4 20h16" /></>);
export const IconArrowLeft = mk(<path d="M19 12H5M11 6l-6 6 6 6" />);
export const IconArrowRight = mk(<path d="M5 12h14M13 6l6 6-6 6" />);
export const IconPlus = mk(<path d="M12 5v14M5 12h14" />);
export const IconTrash = mk(<><path d="M4 7h16M10 11v6M14 11v6" /><path d="M6 7l1 13h10l1-13M9 7V4h6v3" /></>);
export const IconLock = mk(<><rect x="5" y="11" width="14" height="9" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></>);
export const IconShield = mk(<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6l-8-3Z" />);
export const IconDatabase = mk(<><ellipse cx="12" cy="5" rx="8" ry="3" /><path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6" /></>);
export const IconStream = mk(<><path d="M3 7h12M3 12h18M3 17h9" /><circle cx="19" cy="7" r="2" /><circle cx="16" cy="17" r="2" /></>);
export const IconApi = mk(<><path d="M8 7 3 12l5 5M16 7l5 5-5 5M14 4l-4 16" /></>);
export const IconForm = mk(<><rect x="4" y="3" width="16" height="18" rx="2" /><path d="M8 8h8M8 12h8M8 16h4" /></>);
export const IconRefresh = mk(<><path d="M20 11a8 8 0 0 0-14.9-3M4 13a8 8 0 0 0 14.9 3" /><path d="M20 4v5h-5M4 20v-5h5" /></>);
export const IconFile = mk(<><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Z" /><path d="M14 3v5h5" /></>);
export const IconMenu = mk(<path d="M4 6h16M4 12h16M4 18h16" />);

/** Class glyph: shape + colour + accessible label. Colour is never the only signal. */
export function ClassGlyph({ cls, size = 12, title }: { cls: RecordClass; size?: number; title?: string }) {
  const color = { valid: 'var(--ok)', bad: 'var(--bad)', anomaly: 'var(--warn)', boundary_valid: 'var(--info)' }[cls];
  const label = title ?? { valid: 'Valid', bad: 'Bad', anomaly: 'Anomaly', boundary_valid: 'Boundary' }[cls];
  const shape = {
    valid: <circle cx="6" cy="6" r="5" />,
    bad: <path d="M6 1 11.5 11H.5L6 1Z" />,
    anomaly: <path d="M6 .5 11.5 6 6 11.5.5 6 6 .5Z" />,
    boundary_valid: <rect x="1" y="1" width="10" height="10" rx="1" />,
  }[cls];
  return (
    <svg width={size} height={size} viewBox="0 0 12 12" fill={color} role="img" aria-label={label} style={{ flex: 'none' }}>
      <title>{label}</title>{shape}
    </svg>
  );
}

/** Brand mark: three ledger sheets with the answer key on top (same idea as the 3D object on Start). */
export function LogoMark({ size = 28, className }: { size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden focusable={false} className={className} style={{ flex: 'none' }}>
      <rect width="32" height="32" rx="8" fill="var(--primary)" />
      <path d="M7 22.5 16 26l9-3.5-9-3.5-9 3.5Z" fill="var(--primary-ink)" opacity=".38" />
      <path d="M7 18 16 21.5l9-3.5-9-3.5L7 18Z" fill="var(--primary-ink)" opacity=".66" />
      <path d="M7 13.5 16 17l9-3.5L16 10l-9 3.5Z" fill="var(--brand)" />
      <path d="m12.6 13.4 2.2 1.3 4.6-3" fill="none" stroke="var(--primary-ink)" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
