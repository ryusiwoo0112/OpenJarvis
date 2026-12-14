import { useAppStore } from '../../lib/store';
import { useCoreState } from '../../lib/hud';
import { toSpeakableText } from '../../lib/message-text';
import { t } from '../../i18n';
import { HudCore, HudCoreLabel } from './HudCore';

const CAPTION_MAX = 180;

/** Keep the tail of a long answer, the part being written or read right now. */
function tail(text: string): string {
  if (text.length <= CAPTION_MAX) return text;
  const cut = text.slice(-CAPTION_MAX);
  const space = cut.indexOf(' ');
  return '… ' + (space > 0 && space < 30 ? cut.slice(space + 1) : cut);
}

/**
 * Command-center header for a conversation in the HUD theme: the voice core
 * in the middle and, under it, the latest exchange as live captions.
 */
export function HudStage() {
  const core = useCoreState();
  const messages = useAppStore((s) => s.messages);
  const stream = useAppStore((s) => s.streamState);
  const activeId = useAppStore((s) => s.activeId);

  const live = stream.isStreaming && stream.conversationId === activeId;
  const lastUser = [...messages].reverse().find((m) => m.role === 'user');
  const lastAssistant = [...messages].reverse().find((m) => m.role === 'assistant');
  const answer = toSpeakableText(live ? stream.content : lastAssistant?.content ?? '');

  return (
    <div className="hud-stage" data-state={core}>
      <HudCore state={core} size={150} showLabel={false} />
      <HudCoreLabel state={core} />
      <div className="hud-caption" aria-live="off">
        {lastUser && (
          <p className="hud-caption-user">
            <span className="hud-caption-who">{t('You')}</span>
            {tail(lastUser.content)}
          </p>
        )}
        <p className="hud-caption-answer" data-live={live ? 'true' : undefined}>
          {answer ? tail(answer) : live ? t('Thinking') + '…' : ''}
          {live && <span className="hud-caret" aria-hidden="true" />}
        </p>
      </div>
    </div>
  );
}
