/** Named chats of the Ultron window (server: src/ultron/server/chats.py). */
import { authHeaders } from './api';
import { hub, isSynced } from './phone';

export type Chat = { id: string; title: string; named: boolean; ts: number };

/** History from before chats existed, and lines from older phone apps. */
export const MAIN_CHAT = 'main';
const CURRENT = 'ultron.chat';

export const currentChat = (): string => localStorage.getItem(CURRENT) || MAIN_CHAT;
export const rememberChat = (id: string): void => {
  try {
    localStorage.setItem(CURRENT, id);
  } catch {
    /* private mode: the next visit opens the main chat */
  }
};

/** Pending "say yes first" drafts are kept per conversation, so a yes only counts in its own chat. */
export const conversationId = (chat: string): string => (chat === MAIN_CHAT ? 'voice' : `voice-${chat}`);

/** Every chat, latest first; null when the server can't be reached. */
export async function listChats(): Promise<Chat[] | null> {
  if (!isSynced()) return null;
  try {
    const r = await fetch(`${hub()}/v1/ultron/chats`, { headers: authHeaders() });
    return r.ok ? ((await r.json()).chats as Chat[]) : null;
  } catch {
    return null;
  }
}

/** Ask the model to name a chat after its first message. `local` keeps the message off the cloud. */
export async function nameChat(id: string, local: boolean): Promise<void> {
  await fetch(`${hub()}/v1/ultron/chats/${id}/name`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ local }),
  }).catch(() => undefined);
}

export async function deleteChat(id: string): Promise<boolean> {
  try {
    return (await fetch(`${hub()}/v1/ultron/chats/${id}`, { method: 'DELETE', headers: authHeaders() })).ok;
  } catch {
    return false;
  }
}
