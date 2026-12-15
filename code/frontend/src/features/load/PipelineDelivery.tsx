import { useState } from 'react';
import { PanelCard } from '@/app/StepFrame';
import { Badge, Button, Input, Select, cx, useToast } from '@/components/ui';
import { IconCheck, IconFile, IconLock, IconStream, IconUpload } from '@/components/icons';
import type { DeliveryResult, DeliveryTarget } from '@/lib/api';
import { useDraft } from '@/state/draft';
import { ActionBar, DeliveryProgress, Segmented, bytes, useDelivery } from './shared';

type Where = 'landing' | 'kafka';
type Landing = 'folder' | 's3';

/** Step 9 for Pipeline events: drop the batches in a landing zone, or replay them to a Kafka topic in time order. */
export function PipelineDelivery() {
  const { draft } = useDraft();
  const stream = draft.schema?.entities[0]?.name ?? 'events';
  const [where, setWhere] = useState<Where>('landing');
  const [landing, setLanding] = useState<Landing>('folder');
  const [folder, setFolder] = useState('');
  const [s3, setS3] = useState({ bucket: '', prefix: '', endpoint: '', region: '', accessKey: '', secretKey: '' });
  const [kafka, setKafka] = useState({ bootstrap: 'localhost:9092', topic: stream, checkpointsTopic: `${stream}_checkpoints`, delayMs: '0', security: 'PLAINTEXT', mechanism: 'PLAIN', username: '', password: '' });
  const d = useDelivery();

  const target = (): DeliveryTarget => where === 'kafka'
    ? { kind: 'kafka', ...kafka, delayMs: Number(kafka.delayMs) || 0 }
    : landing === 'folder' ? { kind: 'folder', path: folder.trim() } : { kind: 's3', ...s3 };
  const ready = where === 'kafka' ? !!(kafka.bootstrap.trim() && kafka.topic.trim()) : landing === 'folder' ? !!folder.trim() : !!s3.bucket.trim();
  const sasl = kafka.security.startsWith('SASL');

  return (
    <>
      <p className="max-w-3xl text-[15px] text-muted">Send the event batches where your pipeline reads them: a landing zone it picks files up from, or a Kafka topic it consumes. The planted problems arrive the way they would in production: a missing hour, duplicates, late events.</p>
      <PanelCard title="Destination">
        <Segmented label="Destination type" value={where} onChange={(w) => { setWhere(w); d.reset(); }}
          options={[{ id: 'landing', label: 'Landing zone', icon: <IconUpload size={14} /> }, { id: 'kafka', label: 'Message queue (Kafka)', icon: <IconStream size={14} /> }]} />

        {where === 'landing' && (
          <div className="mt-4 space-y-4">
            <Segmented small label="Landing zone type" value={landing} onChange={(l) => { setLanding(l); d.reset(); }}
              options={[{ id: 'folder', label: 'Folder' }, { id: 's3', label: 'S3 bucket' }]} />
            {landing === 'folder' ? (
              <Input label="Folder" value={folder} autoComplete="off" placeholder="C:\landing\sensor_readings" onChange={(e) => setFolder(e.target.value)}
                hint="On the machine running the SynthForge server. A new subfolder named after the run is created; nothing existing is overwritten." />
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                <Input label="Bucket" value={s3.bucket} autoComplete="off" onChange={(e) => setS3({ ...s3, bucket: e.target.value })} />
                <Input label="Prefix (optional)" value={s3.prefix} autoComplete="off" placeholder="landing/sensor_readings" onChange={(e) => setS3({ ...s3, prefix: e.target.value })} />
                <Input label="Region (optional)" value={s3.region} autoComplete="off" placeholder="eu-west-1" onChange={(e) => setS3({ ...s3, region: e.target.value })} />
                <Input label="Endpoint (S3-compatible only)" value={s3.endpoint} autoComplete="off" placeholder="http://localhost:9000 for MinIO" onChange={(e) => setS3({ ...s3, endpoint: e.target.value })} />
                <Input label="Access key (optional)" value={s3.accessKey} autoComplete="off" onChange={(e) => setS3({ ...s3, accessKey: e.target.value })} />
                <Input label="Secret key (optional)" type="password" value={s3.secretKey} autoComplete="new-password" onChange={(e) => setS3({ ...s3, secretKey: e.target.value })} />
                <p className="text-xs text-muted sm:col-span-2">Leave the keys empty to use the server's own AWS credentials. Files go under <span className="font-mono">{(s3.prefix.trim().replace(/\/+$/, '') || '') + (s3.prefix.trim() ? '/' : '')}{draft.run?.runId}/</span>.</p>
              </div>
            )}
          </div>
        )}

        {where === 'kafka' && (
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <Input className="sm:col-span-2" label="Bootstrap servers" value={kafka.bootstrap} autoComplete="off" placeholder="broker1:9092,broker2:9092" onChange={(e) => setKafka({ ...kafka, bootstrap: e.target.value })} />
            <Input label="Events topic" value={kafka.topic} autoComplete="off" onChange={(e) => setKafka({ ...kafka, topic: e.target.value })} />
            <Input label="Checkpoints topic (optional)" value={kafka.checkpointsTopic} autoComplete="off" onChange={(e) => setKafka({ ...kafka, checkpointsTopic: e.target.value })} />
            <Input label="Delay between batches (ms)" type="number" min={0} max={60000} value={kafka.delayMs} hint="0 sends everything at once; 2000 plays one hour every 2 seconds." onChange={(e) => setKafka({ ...kafka, delayMs: e.target.value })} />
            <Select label="Security" value={kafka.security} onChange={(e) => setKafka({ ...kafka, security: e.target.value })}>
              <option value="PLAINTEXT">PLAINTEXT</option><option value="SSL">SSL</option><option value="SASL_PLAINTEXT">SASL_PLAINTEXT</option><option value="SASL_SSL">SASL_SSL</option>
            </Select>
            {sasl && <>
              <Select label="SASL mechanism" value={kafka.mechanism} onChange={(e) => setKafka({ ...kafka, mechanism: e.target.value })}>
                <option>PLAIN</option><option>SCRAM-SHA-256</option><option>SCRAM-SHA-512</option>
              </Select>
              <span className="hidden sm:block" />
              <Input label="Username" value={kafka.username} autoComplete="off" onChange={(e) => setKafka({ ...kafka, username: e.target.value })} />
              <Input label="Password" type="password" value={kafka.password} autoComplete="new-password" onChange={(e) => setKafka({ ...kafka, password: e.target.value })} />
            </>}
          </div>
        )}

        <ActionBar ready={ready} target={target} running={d.running} onCancel={() => void d.cancel()} onRun={() => d.run(target())}
          testLabel={where === 'kafka' ? 'Test connection' : landing === 'folder' ? 'Check folder' : 'Check bucket'}
          actionLabel={where === 'kafka' ? 'Replay to Kafka' : landing === 'folder' ? 'Copy to folder' : 'Upload to S3'}
          actionIcon={where === 'kafka' ? <IconStream /> : <IconUpload />} />
        {(where === 'kafka' && sasl || landing === 's3' && where === 'landing') && (
          <p className="mt-3 flex items-start gap-2 text-xs text-muted"><IconLock size={13} className="mt-px flex-none" />Keys and passwords are used for this delivery only. They are not saved in the browser, in a configuration or on the server.</p>
        )}
      </PanelCard>

      <DeliveryProgress status={d.status} running={d.running} error={d.startError} unit={where === 'kafka' ? 'events' : 'files'} />
      {d.finished?.state === 'succeeded' && d.finished.result && <PipelineResult r={d.finished.result} elapsedMs={d.finished.elapsedMs} bootstrap={kafka.bootstrap} />}
    </>
  );
}

function PipelineResult({ r, elapsedMs, bootstrap }: { r: DeliveryResult; elapsedMs: number; bootstrap: string }) {
  const toast = useToast();
  const copy = (t: string) => { void navigator.clipboard?.writeText(t); toast.push({ tone: 'success', text: 'Copied.' }); };
  if (r.kind === 'folder' || r.kind === 's3') {
    return (
      <PanelCard title="Delivered" aside={<Badge tone="ok"><IconCheck size={12} /> {(elapsedMs / 1000).toFixed(1)} s</Badge>}>
        <p className="text-[14px]">{r.files} files ({bytes(r.bytes)}) copied, in their <span className="font-mono">ingest_date=/hour=</span> layout, to:</p>
        <div className="mt-2 flex items-center gap-2 rounded-lg bg-surface-2 px-3 py-2">
          <IconFile size={14} className="flex-none text-faint" /><code className="min-w-0 flex-1 truncate font-mono text-[12.5px]">{r.location}</code>
          <Button size="sm" variant="ghost" onClick={() => copy(r.location)}>Copy</Button>
        </div>
        <p className="mt-2 text-xs text-muted"><span className="font-mono">_checkpoints.jsonl</span> sits beside the batches. Point your pipeline at this location and compare what it reports with the answer key on Validate.</p>
      </PanelCard>
    );
  }
  if (r.kind !== 'kafka') return null;
  const max = Math.max(1, ...r.batches.map((b) => b.events));
  const cmd = `kafka-console-consumer --bootstrap-server ${bootstrap} --topic ${r.topic} --from-beginning --property print.key=true --property print.headers=true`;
  return (
    <PanelCard title="Replayed" aside={<Badge tone="ok"><IconCheck size={12} /> {(elapsedMs / 1000).toFixed(1)} s</Badge>}>
      <p className="text-[14px]">{r.messages.toLocaleString()} events in {r.batches.length} batches to <span className="font-mono">{r.topic}</span>{r.checkpointsTopic && <>, checkpoints to <span className="font-mono">{r.checkpointsTopic}</span></>}.</p>
      <ol aria-label="Batches in the order sent" className="mt-3 flex items-end gap-1">
        {r.batches.map((b) => (
          <li key={`${b.ingestDate}-${b.hour}`} className="flex min-w-0 flex-1 flex-col items-center gap-1" title={`${b.ingestDate} hour ${String(b.hour).padStart(2, '0')}: ${b.events} events`}>
            <span className="block w-full rounded-t" style={{ height: `${Math.max(6, (b.events / max) * 56)}px`, background: "color-mix(in srgb, var(--brand) 70%, transparent)" }} />
            <span className="font-mono text-[10px] text-faint">{String(b.hour).padStart(2, '0')}</span>
          </li>
        ))}
      </ol>
      {r.gaps.length > 0 && <p className={cx('mt-3 rounded-lg bg-warn-bg px-3 py-2 text-[13px] text-warn')}><strong className="font-semibold">Not sent:</strong> {r.gaps.join(', ')}. That is the planted missing batch; your pipeline should notice the gap.</p>}
      <p className="mt-3 text-xs text-muted">Each message is one event as written, keyed by its id, with headers <span className="font-mono">synthforge-run</span>, <span className="font-mono">ingest-date</span>, <span className="font-mono">hour</span> and <span className="font-mono">checkpoint-id</span>. Check it with:</p>
      <div className="mt-1.5 flex items-center gap-2 rounded-lg bg-surface-2 px-3 py-2">
        <code className="min-w-0 flex-1 truncate font-mono text-[12px]" title={cmd}>{cmd}</code>
        <Button size="sm" variant="ghost" onClick={() => copy(cmd)}>Copy</Button>
      </div>
    </PanelCard>
  );
}
