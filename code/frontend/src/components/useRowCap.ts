import { useEffect, useLayoutEffect, useRef, useState } from 'react';

/**
 * Caps a list at its first `visible` rows; the rest scroll inside the box. The height is measured from the
 * last visible row (marked data-row), so rows of any height fit exactly. A newly added row is scrolled into view.
 * `media` limits the cap to a screen size (for example only wide screens).
 */
export function useRowCap(count: number, visible: number, media?: string, deps: unknown[] = []) {
  const box = useRef<HTMLDivElement>(null);
  const [cap, setCap] = useState<number | undefined>(undefined);
  useLayoutEffect(() => {
    const measure = () => {
      const el = box.current;
      if (!el || count <= visible || (media && !(typeof window.matchMedia === 'function' && window.matchMedia(media).matches))) { setCap(undefined); return; }
      const row = el.querySelectorAll<HTMLElement>('[data-row]')[visible - 1];
      setCap(row && row.offsetHeight > 0 ? row.offsetTop + row.offsetHeight + 1 : undefined);   // no layout (tests): no cap
    };
    measure();
    window.addEventListener('resize', measure);
    return () => window.removeEventListener('resize', measure);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [count, visible, media, ...deps]);
  const prev = useRef(count);
  useEffect(() => {
    if (count > prev.current && box.current) box.current.scrollTo({ top: box.current.scrollHeight, behavior: 'smooth' });
    prev.current = count;
  }, [count]);
  return {
    box,
    capped: cap !== undefined,
    boxProps: {
      ref: box,
      style: cap !== undefined ? { maxHeight: cap } : undefined,
      className: cap !== undefined ? 'relative overflow-y-auto overscroll-contain [scrollbar-gutter:stable]' : 'relative',
    },
  };
}
