/**
 * Shared state for the HUD theme.
 *
 * The voice core in the HUD reacts to the microphone, the model and voice
 * output. Those live in different components, so they publish what the core
 * needs here instead of the core reaching into each of them.
 */
import { create } from 'zustand';
import type { SpeechState } from '../hooks/useSpeech';
import { useAppStore } from './store';
import { useTtsStore } from './tts';

interface HudStore {
  micState: SpeechState;
  /** Smoothed input level, 0..1, while recording. */
  micLevel: number;
  /** Backend health as last seen by the layout; null while unknown. */
  apiReachable: boolean | null;
  setApiReachable: (v: boolean | null) => void;
  setMicState: (s: SpeechState) => void;
  setMicLevel: (l: number) => void;
}

export const useHudStore = create<HudStore>((set) => ({
  micState: 'idle',
  micLevel: 0,
  apiReachable: null,
  setApiReachable: (apiReachable) => set({ apiReachable }),
  setMicState: (micState) => set({ micState, ...(micState === 'idle' ? { micLevel: 0 } : {}) }),
  setMicLevel: (micLevel) => set({ micLevel }),
}));

export type CoreState = 'idle' | 'listening' | 'processing' | 'thinking' | 'speaking' | 'offline';

/** One state for the voice core, by priority: what the user is doing first. */
export function useCoreState(): CoreState {
  const apiReachable = useHudStore((s) => s.apiReachable);
  const mic = useHudStore((s) => s.micState);
  const streaming = useAppStore((s) => s.streamState.isStreaming);
  const tts = useTtsStore((s) => s.state);
  if (apiReachable === false) return 'offline';
  if (mic === 'recording') return 'listening';
  if (mic === 'transcribing') return 'processing';
  if (streaming) return 'thinking';
  if (tts === 'speaking' || tts === 'loading') return 'speaking';
  return 'idle';
}

export function useIsHud(): boolean {
  return useAppStore((s) => s.settings.theme === 'hud');
}

/** Events the HUD sends to the chat input, which owns the text and the mic. */
export const HUD_PREFILL_EVENT = 'oj-hud-prefill';
export const HUD_MIC_EVENT = 'oj-hud-toggle-mic';
