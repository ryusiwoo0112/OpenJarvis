import { Newspaper, CalendarClock, Mail, Activity } from 'lucide-react';
import { HUD_PREFILL_EVENT, useCoreState } from '../../lib/hud';
import { t } from '../../i18n';
import { HudCore, HudCoreLabel } from './HudCore';

const COMMANDS = [
  { icon: Newspaper, label: 'Briefing', prompt: 'Give me my briefing for today.' },
  { icon: CalendarClock, label: 'Schedule', prompt: 'What is on my schedule today?' },
  { icon: Mail, label: 'Inbox', prompt: 'Summarize my important unread email.' },
  { icon: Activity, label: 'Diagnostics', prompt: 'Run a system check and tell me the status.' },
];

/**
 * Empty chat in the HUD theme: the voice core, a greeting and quick commands.
 * The readout columns around it come from the chat page layout.
 */
export function HudHome({ greeting }: { greeting: string }) {
  const core = useCoreState();
  return (
    <div className="hud-home">
      <div className="hud-home-center">
        <div className="hud-core-frame">
          <HudCore state={core} size={300} showLabel={false} />
        </div>
        <HudCoreLabel state={core} />
        <h2 className="hud-home-greeting">{greeting}</h2>
        <p className="hud-home-sub">{t('Click the core to talk, or pick a command.')}</p>
        <div className="hud-commands" role="list">
          {COMMANDS.map((c, i) => (
            <button
              key={c.label}
              role="listitem"
              type="button"
              className="hud-command"
              onClick={() => window.dispatchEvent(new CustomEvent(HUD_PREFILL_EVENT, { detail: t(c.prompt) }))}
            >
              <span className="hud-command-idx hud-num">{String(i + 1).padStart(2, '0')}</span>
              <c.icon size={15} aria-hidden="true" />
              <span>{t(c.label)}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
