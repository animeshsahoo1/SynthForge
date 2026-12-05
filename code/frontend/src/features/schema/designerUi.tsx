import { Button, Card } from '@/components/ui';
export { Badge, Button, Card, Checkbox, Dialog, Input } from '@/components/ui';

export function EmptyStateSlot({ onAdd }: { onAdd: () => void }) {
  return (
    <Card className="grid place-items-center gap-2 py-10 text-center">
      <h2 className="font-semibold">No entities yet</h2>
      <p className="text-muted">A schema needs at least one entity with one field.</p>
      <Button variant="primary" onClick={onAdd}>Add entity</Button>
    </Card>
  );
}
