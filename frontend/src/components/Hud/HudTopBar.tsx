import { useEffect, useState } from 'react';
import { Maximize2, Minimize2 } from 'lucide-react';
import { useAppStore } from '../../lib/store';
import { useCoreState } from '../../lib/hud';
import { getLocale, t } from '../../i18n';
import { HudCore } from './HudCore';

function useNow(intervalMs = 1000): Date {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), intervalMs);
    return () => clearInterval(id);
  }, [intervalMs]);
  return now;
}

/**
 * Status strip across the top of the HUD: link to the backend, the active
 * model and engine, session token use, and a clock in the user's time zone.
 */
export function HudTopBar({ apiReachable }: { apiReachable: boolean | null }) {
  const now = useNow();
  const timeZone = useAppStore((s) => s.settings.timeZone) || undefined;
  const selectedModel = useAppStore((s) => s.selectedModel);
  const serverInfo = useAppStore((s) => s.serverInfo);
  const savings = useAppStore((s) => s.savings);
  const core = useCoreState();

  const locale = getLocale() === 'ko' ? 'ko-KR' : 'en-US';
  let time = '';
  let date = '';
  try {
    time = now.toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false, timeZone });
    date = now.toLocaleDateString(locale, { year: 'numeric', month: '2-digit', day: '2-digit', weekday: 'short', timeZone });
  } catch {
    time = now.toLocaleTimeString();
    date = now.toLocaleDateString();
  }

  const [fullscreen, setFullscreen] = useState(() => typeof document !== 'undefined' && !!document.fullscreenElement);
  useEffect(() => {
    const on = () => setFullscreen(!!document.fullscreenElement);
    document.addEventListener('fullscreenchange', on);
    return () => document.removeEventListener('fullscreenchange', on);
  }, []);
  // Command-center mode: full screen with the chat list tucked away.
  const toggleFullscreen = () => {
    if (document.fullscreenElement) {
      void document.exitFullscreen().catch(() => {});
      useAppStore.getState().setSidebarOpen(true);
    } else {
      useAppStore.getState().setSidebarOpen(false);
      void document.documentElement.requestFullscreen?.().catch(() => {});
    }
  };

  const link = apiReachable === false ? 'offline' : apiReachable === null ? 'checking' : 'online';
  const model = selectedModel || serverInfo?.model || t('No model');
  const tokens = savings?.total_tokens ?? 0;

  return (
    <header className="hud-topbar" role="banner">
      <div className="hud-topbar-brand">
        <HudCore state={core} size={22} interactive={false} showLabel={false} />
        <span className="hud-brand-text">OPENJARVIS</span>
        <span className="hud-topbar-sep" aria-hidden="true">//</span>
        <span className="hud-topbar-dim">{t('Personal AI system')}</span>
      </div>

      <dl className="hud-topbar-stats">
        <div className="hud-stat" data-tone={link === 'offline' ? 'error' : link === 'online' ? 'ok' : 'dim'}>
          <dt>{t('Link')}</dt>
          <dd>
            <span className="hud-stat-dot" aria-hidden="true" />
            {link === 'online' ? t('Online') : link === 'offline' ? t('Offline') : t('Checking')}
          </dd>
        </div>
        <div className="hud-stat">
          <dt>{t('Model')}</dt>
          <dd className="hud-stat-trunc" title={model}>{model}</dd>
        </div>
        {serverInfo?.engine && (
          <div className="hud-stat hud-hide-sm">
            <dt>{t('Engine')}</dt>
            <dd>{serverInfo.engine}</dd>
          </div>
        )}
        <div className="hud-stat hud-hide-sm">
          <dt>{t('Tokens')}</dt>
          <dd className="hud-num">{tokens.toLocaleString()}</dd>
        </div>
      </dl>

      <div className="hud-topbar-clock">
        <span className="hud-topbar-dim">{date}</span>
        <time className="hud-num hud-clock" dateTime={now.toISOString()}>{time}</time>
        <button
          type="button"
          className="hud-topbar-btn"
          onClick={toggleFullscreen}
          aria-pressed={fullscreen}
          title={fullscreen ? t('Exit command center') : t('Command center (full screen)')}
          aria-label={fullscreen ? t('Exit command center') : t('Command center (full screen)')}
        >
          {fullscreen ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
        </button>
      </div>
    </header>
  );
}
