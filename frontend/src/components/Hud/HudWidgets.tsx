import { useEffect, useState, type ReactNode } from 'react';
import { useAppStore } from '../../lib/store';
import { getLocale } from '../../i18n';
import { getBase, authHeaders, fetchManagedAgents, type ManagedAgent } from '../../lib/api';
import type { CoreState } from '../../lib/hud';
import { t } from '../../i18n';

/** Glass panel with a technical caption and bracketed corners. */
export function HudPanel({ title, tag, children, className = '' }: { title: string; tag?: string; children: ReactNode; className?: string }) {
  return (
    <section className={`hud-panel-box ${className}`} aria-label={title}>
      <header className="hud-panel-head">
        <span>{title}</span>
        {tag && <span className="hud-panel-tag">{tag}</span>}
      </header>
      {children}
    </section>
  );
}

/** Ring gauge: value as an arc, 0..max. */
export function HudGauge({ value, max, unit, label, tone = 'cyan' }: { value: number | null; max: number; unit: string; label: string; tone?: 'cyan' | 'amber' }) {
  const r = 26;
  const c = 2 * Math.PI * r;
  const frac = value == null ? 0 : Math.max(0, Math.min(1, value / max));
  return (
    <div className="hud-gauge" data-tone={tone}>
      <svg viewBox="-32 -32 64 64" width="72" height="72" aria-hidden="true">
        <circle r={r} fill="none" stroke="currentColor" strokeOpacity="0.15" strokeWidth="5" strokeDasharray={`${c * 0.75} ${c}`} transform="rotate(135)" />
        <circle r={r} fill="none" stroke="currentColor" strokeWidth="5" strokeDasharray={`${c * 0.75 * frac} ${c}`} transform="rotate(135)" strokeLinecap="round" />
        <text y="5" textAnchor="middle" className="hud-gauge-value">{value == null ? '--' : Math.round(value)}</text>
      </svg>
      <div className="hud-gauge-label">{label}<span>{unit}</span></div>
    </div>
  );
}

interface EnergyData {
  avg_power_w?: number;
  cpu_temp_c?: number | null;
  gpu_temp_c?: number | null;
}

export function HudPowerPanel() {
  const liveEnergy = useAppStore((s) => s.liveEnergy);
  const [energy, setEnergy] = useState<EnergyData | null>(null);
  useEffect(() => {
    let alive = true;
    const load = () =>
      fetch(`${getBase()}/v1/telemetry/energy`, { headers: authHeaders() })
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => { if (alive && d) setEnergy(d as EnergyData); })
        .catch(() => {});
    load();
    const id = setInterval(load, 5000);
    return () => { alive = false; clearInterval(id); };
  }, []);
  const power = liveEnergy?.power_w ?? energy?.avg_power_w ?? null;
  return (
    <HudPanel title={t('Power')} tag={t('Device')}>
      <div className="hud-gauges">
        <HudGauge value={power} max={300} unit="W" label={t('Power draw')} />
        <HudGauge value={energy?.gpu_temp_c ?? energy?.cpu_temp_c ?? null} max={100} unit="°C" label={energy?.gpu_temp_c != null ? t('GPU temp') : t('CPU temp')} tone="amber" />
      </div>
    </HudPanel>
  );
}

export function HudLogPanel() {
  const logs = useAppStore((s) => s.logEntries);
  const recent = logs.slice(-7).reverse();
  return (
    <HudPanel title={t('System log')} tag={t('Live')} className="hud-panel-grow">
      {recent.length === 0 ? (
        <p className="hud-empty">{t('No activity yet')}</p>
      ) : (
        <ol className="hud-log">
          {recent.map((l, i) => (
            <li key={`${l.timestamp}-${i}`} data-level={l.level}>
              <span className="hud-num">{new Date(l.timestamp).toLocaleTimeString('en-GB', { hour12: false })}</span>
              <span className="hud-log-msg">{l.message}</span>
            </li>
          ))}
        </ol>
      )}
    </HudPanel>
  );
}

const ACTIVE_STATUSES: ManagedAgent['status'][] = ['running', 'needs_attention', 'stalled', 'error'];

export function HudAgentsPanel() {
  const [agents, setAgents] = useState<ManagedAgent[] | null>(null);
  useEffect(() => {
    let alive = true;
    const load = () => fetchManagedAgents().then((a) => alive && setAgents(a)).catch(() => alive && setAgents(null));
    load();
    const id = setInterval(load, 30000);
    return () => { alive = false; clearInterval(id); };
  }, []);
  const list = (agents ?? []).filter((a) => a.status !== 'archived').slice(0, 5);
  const active = list.filter((a) => ACTIVE_STATUSES.includes(a.status)).length;
  return (
    <HudPanel title={t('Agents')} tag={t('{{n}} active', { n: active })}>
      {list.length === 0 ? (
        <p className="hud-empty">{agents === null ? t('Agent service unavailable') : t('No agents yet')}</p>
      ) : (
        <ul className="hud-agents">
          {list.map((a) => (
            <li key={a.id} data-status={a.status}>
              <span className="hud-agent-dot" aria-hidden="true" />
              <span className="hud-agent-name">{a.name}</span>
              <span className="hud-agent-status">{t(a.status)}</span>
            </li>
          ))}
        </ul>
      )}
    </HudPanel>
  );
}

/** A heartbeat-style trace that speeds up while the assistant is busy. */
export function HudWave({ state }: { state: CoreState }) {
  return (
    <div className="hud-wave" data-state={state} aria-hidden="true">
      <svg viewBox="0 0 200 40" preserveAspectRatio="none">
        <path
          d="M0 20 H40 L46 20 L50 8 L55 32 L60 14 L64 20 H110 L114 20 L118 4 L123 36 L128 12 L132 20 H200"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
    </div>
  );
}

export function HudSessionPanel({ state }: { state: CoreState }) {
  const savings = useAppStore((s) => s.savings);
  const conversations = useAppStore((s) => s.conversations);
  return (
    <HudPanel title={t('Session')} tag={t('Local')}>
      <dl className="hud-kv">
        <div><dt>{t('Requests')}</dt><dd className="hud-num">{(savings?.total_calls ?? 0).toLocaleString()}</dd></div>
        <div><dt>{t('Tokens')}</dt><dd className="hud-num">{(savings?.total_tokens ?? 0).toLocaleString()}</dd></div>
        <div><dt>{t('Chats')}</dt><dd className="hud-num">{conversations.length}</dd></div>
      </dl>
      <HudWave state={state} />
    </HudPanel>
  );
}

export function HudSideLeft() {
  return (
    <div className="hud-side hud-side-left">
      <HudPowerPanel />
      <HudLogPanel />
    </div>
  );
}

export function HudSideRight({ state }: { state: CoreState }) {
  return (
    <div className="hud-side hud-side-right">
      <HudClockPanel />
      <HudAgentsPanel />
      <HudSessionPanel state={state} />
    </div>
  );
}

/** Large clock with date, in the user's chosen time zone. */
export function HudClockPanel() {
  const [now, setNow] = useState(() => new Date());
  const timeZone = useAppStore((s) => s.settings.timeZone) || undefined;
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(id);
  }, []);
  const locale = getLocale() === 'ko' ? 'ko-KR' : 'en-US';
  const fmt = (o: Intl.DateTimeFormatOptions) => {
    try { return now.toLocaleString(locale, { ...o, timeZone }); } catch { return now.toLocaleString(locale, o); }
  };
  const hm = fmt({ hour: '2-digit', minute: '2-digit', hour12: false });
  const sec = fmt({ second: '2-digit' }).replace(/\D/g, '').padStart(2, '0');
  return (
    <div className="hud-bigclock" role="timer" aria-label={fmt({ dateStyle: 'full', timeStyle: 'medium' })}>
      <div className="hud-bigclock-time hud-num">{hm}<span>{sec}</span></div>
      <div className="hud-bigclock-date">{fmt({ year: 'numeric', month: '2-digit', day: '2-digit', weekday: 'long' })}</div>
    </div>
  );
}
