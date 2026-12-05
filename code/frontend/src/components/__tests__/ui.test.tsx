import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Button, Dialog, Input, Tabs, ToastProvider, Tooltip, useToast } from '../ui';
import { ErrorState, EmptyState, SourceBanner } from '../feedback';
import { Stepper, type StepStatus } from '../Stepper';
import { ApiError } from '@/lib/api';
import { STEPS, type StepId } from '@/lib/journey';
import { useState } from 'react';

const status = (cur: StepId): Record<StepId, StepStatus> => Object.fromEntries(STEPS.map((s) => [s.id, s.id === cur ? 'current' : s.n < STEPS.find((x) => x.id === cur)!.n ? 'complete' : 'blocked'])) as Record<StepId, StepStatus>;

describe('primitives', () => {
  it('Button shows busy state and blocks clicks while loading', async () => {
    const fn = vi.fn();
    render(<Button loading onClick={fn}>Save</Button>);
    const b = screen.getByRole('button', { name: /save/i });
    expect(b).toBeDisabled();
    expect(b).toHaveAttribute('aria-busy', 'true');
    await userEvent.click(b);
    expect(fn).not.toHaveBeenCalled();
  });

  it('Input links label, hint and error for assistive tech', () => {
    render(<Input label="Seed" error="Required" />);
    const i = screen.getByLabelText('Seed');
    expect(i).toHaveAttribute('aria-invalid', 'true');
    expect(i.getAttribute('aria-describedby')).toBeTruthy();
    expect(screen.getByRole('alert')).toHaveTextContent('Required');
  });

  it('Tabs support arrow-key navigation', async () => {
    const T = () => { const [v, s] = useState('a'); return <Tabs label="t" value={v} onChange={s} tabs={[{ id: 'a', label: 'A' }, { id: 'b', label: 'B' }]} />; };
    render(<T />);
    screen.getByRole('tab', { name: 'A' }).focus();
    await userEvent.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: 'B' })).toHaveAttribute('aria-selected', 'true');
  });

  it('Dialog closes on Escape and exposes modal semantics', async () => {
    const onClose = vi.fn();
    render(<Dialog open onClose={onClose} title="Discard?">body</Dialog>);
    expect(screen.getByRole('dialog', { name: 'Discard?' })).toHaveAttribute('aria-modal', 'true');
    await userEvent.keyboard('{Escape}');
    expect(onClose).toHaveBeenCalled();
  });

  it('Tooltip appears on focus', async () => {
    render(<Tooltip text="Why red"><button>x</button></Tooltip>);
    await userEvent.tab();
    expect(screen.getByRole('tooltip')).toHaveTextContent('Why red');
  });

  it('Toast announces in a polite live region', async () => {
    const C = () => { const t = useToast(); return <button onClick={() => t.push({ tone: 'success', text: 'Saved' })}>go</button>; };
    render(<ToastProvider><C /></ToastProvider>);
    await userEvent.click(screen.getByText('go'));
    expect(screen.getByText('Saved').closest('[aria-live]')).toHaveAttribute('aria-live', 'polite');
  });
});

describe('feedback', () => {
  it('ErrorState explains the failure and offers retry', async () => {
    const retry = vi.fn();
    render(<ErrorState error={new ApiError('network', 'Failed to fetch')} onRetry={retry} />);
    expect(screen.getByRole('alert')).toHaveTextContent('Cannot reach the server');
    await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
    expect(retry).toHaveBeenCalled();
  });
  it('EmptyState renders title and action', () => {
    render(<EmptyState title="Nothing yet" action={<button>Add</button>}>Hint</EmptyState>);
    expect(screen.getByText('Nothing yet')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Add' })).toBeInTheDocument();
  });
  it('SourceBanner only shows for fixture data', () => {
    const { rerender } = render(<SourceBanner source="fixture" />);
    expect(screen.getByRole('note')).toHaveTextContent(/not live backend output/i);
    rerender(<SourceBanner source="live" />);
    expect(screen.queryByRole('note')).toBeNull();
  });
});

describe('Stepper', () => {
  it('lists all eight steps, marks current, locks future steps', () => {
    render(<Stepper current="scenario" status={status('scenario')} onNavigate={() => {}} blockedReason={{ generate: 'Finish the scenario' }} />);
    const items = screen.getAllByRole('listitem');
    expect(items).toHaveLength(8);
    expect(screen.getByRole('button', { name: /Scenario/ })).toHaveAttribute('aria-current', 'step');
    expect(screen.getByRole('button', { name: /Generate/ })).toHaveAttribute('aria-disabled', 'true');
    expect(screen.getByText('Step 4 of 8: Scenario')).toBeInTheDocument();
  });
  it('navigates to available steps but not blocked ones', async () => {
    const nav = vi.fn();
    render(<Stepper current="scenario" status={status('scenario')} onNavigate={nav} />);
    await userEvent.click(screen.getByRole('button', { name: /Schema/ }));
    expect(nav).toHaveBeenCalledWith('schema');
    nav.mockClear();
    await userEvent.click(screen.getByRole('button', { name: /Results/ }));
    expect(nav).not.toHaveBeenCalled();
  });
});
