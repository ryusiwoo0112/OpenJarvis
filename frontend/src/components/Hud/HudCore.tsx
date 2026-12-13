import { useEffect, useId, useState } from 'react';
import { HUD_MIC_EVENT, useHudStore, type CoreState } from '../../lib/hud';
import { t } from '../../i18n';

const STATE_LABEL: Record<CoreState, string> = {
  idle: 'Standing by',
  listening: 'Listening',
  processing: 'Recognizing speech',
  thinking: 'Thinking',
  speaking: 'Speaking',
  offline: 'Offline',
};

const TICKS = Array.from({ length: 72 }, (_, i) => i);
const BARS = Array.from({ length: 48 }, (_, i) => i);
const SEGMENTS = Array.from({ length: 12 }, (_, i) => i);

/**
 * The HUD's voice core: concentric rings that show what the assistant is
 * doing. It listens to the microphone level while recording, so the inner
 * bars move with the user's voice. Clicking it starts or stops voice input.
 */
export function HudCore({
  state,
  size = 280,
  interactive = true,
  showLabel = true,
}: {
  state: CoreState;
  size?: number;
  interactive?: boolean;
  showLabel?: boolean;
}) {
  const level = useHudStore((s) => s.micLevel);
  const fillId = `hud-core-fill-${useId().replace(/:/g, '')}`;
  const [phase, setPhase] = useState(0);

  // Gentle idle motion for the bars while the assistant talks or thinks.
  // Listening uses the real microphone level instead.
  const animatedBars = state === 'speaking' || state === 'thinking';
  useEffect(() => {
    if (!animatedBars) return;
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;
    let raf = 0;
    const loop = (ts: number) => {
      setPhase(ts / 1000);
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, [animatedBars]);

  const energy =
    state === 'listening' ? level
    : state === 'speaking' ? 0.45 + 0.25 * Math.sin(phase * 5)
    : state === 'thinking' ? 0.18
    : 0;

  const Tag = interactive ? 'button' : 'div';

  return (
    <div className="hud-core-wrap" data-state={state}>
      <Tag
        {...(interactive
          ? {
              type: 'button' as const,
              onClick: () => window.dispatchEvent(new Event(HUD_MIC_EVENT)),
              'aria-label': state === 'listening' ? t('Stop listening') : t('Talk to OpenJarvis'),
              title: state === 'listening' ? t('Stop listening') : t('Talk to OpenJarvis'),
            }
          : { 'aria-hidden': true })}
        className="hud-core"
        data-state={state}
        style={{ width: size, height: size }}
      >
        <svg viewBox="-150 -150 300 300" width={size} height={size} role="presentation">
          <defs>
            <radialGradient id={fillId} cx="0" cy="0" r="1" gradientUnits="objectBoundingBox">
              <stop offset="0%" stopColor="currentColor" stopOpacity="0.55" />
              <stop offset="55%" stopColor="currentColor" stopOpacity="0.12" />
              <stop offset="100%" stopColor="currentColor" stopOpacity="0" />
            </radialGradient>
          </defs>

          {/* Outer scale */}
          <g className="hud-ring hud-ring--slow">
            <circle r="142" fill="none" stroke="currentColor" strokeOpacity="0.18" strokeWidth="1" />
            {TICKS.map((i) => {
              const major = i % 6 === 0;
              return (
                <line
                  key={i}
                  x1="0"
                  y1={-142}
                  x2="0"
                  y2={major ? -130 : -136}
                  stroke="currentColor"
                  strokeOpacity={major ? 0.7 : 0.28}
                  strokeWidth={major ? 1.6 : 1}
                  transform={`rotate(${i * 5})`}
                />
              );
            })}
          </g>

          {/* Broken arcs */}
          <g className="hud-ring hud-ring--reverse">
            <circle
              r="120"
              fill="none"
              stroke="currentColor"
              strokeOpacity="0.55"
              strokeWidth="2"
              strokeDasharray="150 40 60 40 90 374"
              strokeLinecap="round"
            />
            <circle r="112" fill="none" stroke="currentColor" strokeOpacity="0.15" strokeWidth="6" strokeDasharray="2 6" />
          </g>

          {/* Segmented ring */}
          <g className="hud-ring hud-ring--mid">
            {SEGMENTS.map((i) => (
              <path
                key={i}
                d={arcPath(96, i * 30 + 3, i * 30 + 25)}
                fill="none"
                stroke="currentColor"
                strokeWidth="5"
                strokeOpacity={i % 4 === 0 ? 0.85 : 0.35}
                className="hud-seg"
                style={{ animationDelay: `${i * 0.12}s` }}
              />
            ))}
          </g>

          {/* Voice bars */}
          <g className="hud-bars">
            {BARS.map((i) => {
              const wobble = 0.55 + 0.45 * Math.sin(i * 1.9 + phase * 3);
              const len = 4 + energy * 26 * wobble;
              return (
                <line
                  key={i}
                  x1="0"
                  y1={-70}
                  x2="0"
                  y2={-70 - len}
                  stroke="currentColor"
                  strokeOpacity={0.35 + energy * 0.6}
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  transform={`rotate(${(i * 360) / BARS.length})`}
                />
              );
            })}
          </g>

          {/* Core */}
          <circle r="66" fill={`url(#${fillId})`} />
          <circle r="54" fill="none" stroke="currentColor" strokeOpacity="0.6" strokeWidth="1.2" />
          <circle
            r={30 + energy * 10}
            fill="currentColor"
            fillOpacity={0.14 + energy * 0.25}
            stroke="currentColor"
            strokeWidth="2"
            className="hud-core-heart"
          />
          <circle r="6" fill="currentColor" className="hud-core-dot" />

          {/* Speaking ripples */}
          {state === 'speaking' && (
            <g className="hud-ripples">
              <circle r="60" fill="none" stroke="currentColor" strokeWidth="1.5" />
              <circle r="60" fill="none" stroke="currentColor" strokeWidth="1.5" style={{ animationDelay: '0.8s' }} />
            </g>
          )}
        </svg>
      </Tag>
      {showLabel && <HudCoreLabel state={state} />}
    </div>
  );
}

function arcPath(r: number, startDeg: number, endDeg: number): string {
  const toXY = (deg: number) => {
    const rad = ((deg - 90) * Math.PI) / 180;
    return `${(r * Math.cos(rad)).toFixed(2)} ${(r * Math.sin(rad)).toFixed(2)}`;
  };
  return `M ${toXY(startDeg)} A ${r} ${r} 0 0 1 ${toXY(endDeg)}`;
}

/** "Standing by", "Listening"… with a status light. */
export function HudCoreLabel({ state }: { state: CoreState }) {
  return (
    <div className="hud-core-label" data-state={state} aria-live="polite">
      <span className="hud-core-label-dot" />
      {t(STATE_LABEL[state])}
    </div>
  );
}

export function coreStateLabel(state: CoreState): string {
  return t(STATE_LABEL[state]);
}
