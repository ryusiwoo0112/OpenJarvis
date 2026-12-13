import { useEffect, useState } from 'react';
import { t } from '../../i18n';

const SESSION_KEY = 'oj-hud-booted';
const STEP_MS = 260;

/**
 * Short start-up sequence shown once per session when the HUD theme is on.
 * Skipped for reduced motion, and any click or key dismisses it.
 */
export function HudBoot() {
  const [visible, setVisible] = useState(() => {
    try {
      if (sessionStorage.getItem(SESSION_KEY)) return false;
      if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return false;
    } catch {
      return false;
    }
    return true;
  });
  const [step, setStep] = useState(0);

  const lines = [
    t('Initializing core systems'),
    t('Loading Korean language module'),
    t('Connecting to local inference engine'),
    t('Calibrating voice interface'),
    t('All systems online'),
  ];

  useEffect(() => {
    if (!visible) return;
    try { sessionStorage.setItem(SESSION_KEY, '1'); } catch { /* ignore */ }
    const id = setInterval(() => setStep((s) => s + 1), STEP_MS);
    const done = setTimeout(() => setVisible(false), STEP_MS * (lines.length + 2));
    const skip = () => setVisible(false);
    window.addEventListener('keydown', skip);
    return () => {
      clearInterval(id);
      clearTimeout(done);
      window.removeEventListener('keydown', skip);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [visible]);

  if (!visible) return null;

  return (
    <div className="hud-boot" onClick={() => setVisible(false)} role="status" aria-label={t('Starting up')}>
      <div className="hud-boot-inner">
        <div className="hud-boot-title">OPENJARVIS</div>
        <div className="hud-boot-bar"><span style={{ width: `${Math.min(100, (step / lines.length) * 100)}%` }} /></div>
        <ul className="hud-boot-lines">
          {lines.slice(0, step).map((line, i) => (
            <li key={line}>
              <span className="hud-num">[{String(i + 1).padStart(2, '0')}]</span> {line}
              <span className="hud-boot-ok">{i === lines.length - 1 ? '' : ' OK'}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
