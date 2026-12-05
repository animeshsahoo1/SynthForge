import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { WebFormPanel } from '../WebFormPanel';
import { api } from '@/lib/api';

describe('web form tests panel', () => {
  it('starts on automatic and reports each choice', async () => {
    const scenario = await api.getDefaultScenario('form');
    const onChange = vi.fn();
    render(<WebFormPanel scenario={scenario} onChange={onChange} />);
    expect(screen.getByLabelText('Boundary pairs')).toHaveValue('auto');
    expect(screen.getByLabelText('Form-style bad inputs')).toHaveValue('auto');
    await userEvent.selectOptions(screen.getByLabelText('Boundary pairs'), 'all');
    expect(onChange).toHaveBeenLastCalledWith({ boundaryPairs: 'all' });
    await userEvent.selectOptions(screen.getByLabelText('Form-style bad inputs'), 'within_budget');
    expect(onChange).toHaveBeenLastCalledWith({ badInputs: 'within_budget' });
  });
});
