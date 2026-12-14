import { ChatArea } from '../components/Chat/ChatArea';
import { SystemPanel } from '../components/Chat/SystemPanel';
import { HudSideLeft, HudSideRight } from '../components/Hud/HudWidgets';
import { useAppStore } from '../lib/store';
import { useCoreState, useIsHud } from '../lib/hud';

export function ChatPage() {
  const systemPanelOpen = useAppStore((s) => s.systemPanelOpen);
  const isHud = useIsHud();

  if (isHud) return <HudChatPage sidesOpen={systemPanelOpen} />;

  return (
    <div className="flex h-full overflow-hidden">
      <div className="flex-1 min-w-0">
        <ChatArea />
      </div>
      {systemPanelOpen && <SystemPanel />}
    </div>
  );
}

/**
 * HUD layout: readout columns on both sides of the conversation. The system
 * panel toggle shows and hides them, and they fold away on narrow windows.
 */
function HudChatPage({ sidesOpen }: { sidesOpen: boolean }) {
  const core = useCoreState();
  return (
    <div className="hud-chat-layout h-full" data-sides={sidesOpen ? 'open' : 'closed'}>
      <div className="hud-chat-grid h-full">
        {sidesOpen && <HudSideLeft />}
        <div className="min-w-0 h-full">
          <ChatArea />
        </div>
        {sidesOpen && <HudSideRight state={core} />}
      </div>
    </div>
  );
}
