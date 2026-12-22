import { useState } from 'react';
import type React from 'react';
import { ChevronDown, Plus, Trash2 } from 'lucide-react';
import type { Chat } from '../lib/chats';

type Props = {
  chats: Chat[];
  current: string;
  onOpenList: () => void;
  onPick: (id: string) => void;
  onNew: () => void;
  /** Resolves false if the chat could not be deleted. */
  onDelete: () => Promise<boolean>;
};

/** The bar over the transcript: which chat is open, switch, new, delete. */
export function UltronChats({ chats, current, onOpenList, onPick, onNew, onDelete }: Props) {
  const [view, setView] = useState<'bar' | 'list' | 'confirm'>('bar');
  const [failed, setFailed] = useState(false);
  const saved = chats.find((c) => c.id === current);
  const title = saved?.title ?? 'New chat';

  // The window listens for Space (mic) and Escape (leave): in here they mean the buttons.
  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.code === 'Space') e.stopPropagation();
    else if (e.key === 'Escape' && view !== 'bar') {
      e.stopPropagation();
      setView('bar');
    }
  };

  return (
    <div className="jv-chats" onKeyDown={onKeyDown}>
      <div className="jv-chatbar">
        <button
          className="jv-chat-title"
          onClick={() => {
            if (view !== 'list') onOpenList();
            setView(view === 'list' ? 'bar' : 'list');
          }}
          aria-expanded={view === 'list'}
          title={title}
        >
          <span>{title}</span>
          <ChevronDown size={15} aria-hidden />
        </button>
        <button className="jv-chat-btn" onClick={() => (setView('bar'), onNew())} aria-label="New chat" title="New chat">
          <Plus size={17} />
        </button>
        <button
          className="jv-chat-btn"
          onClick={() => (setFailed(false), setView(view === 'confirm' ? 'bar' : 'confirm'))}
          disabled={!saved}
          aria-label="Delete this chat"
          title="Delete this chat"
        >
          <Trash2 size={16} />
        </button>
      </div>

      {view === 'list' && (
        <ul className="jv-chat-list" aria-label="Chats">
          {!saved && <li><button className="on" aria-current="true" onClick={() => setView('bar')}>New chat</button></li>}
          {chats.map((c) => (
            <li key={c.id}>
              <button
                className={c.id === current ? 'on' : ''}
                aria-current={c.id === current || undefined}
                title={c.title}
                onClick={() => {
                  setView('bar');
                  if (c.id !== current) onPick(c.id);
                }}
              >
                {c.title}
              </button>
            </li>
          ))}
        </ul>
      )}

      {view === 'confirm' && saved && (
        <div className="jv-chat-confirm" role="alertdialog" aria-label="Delete this chat?">
          <p>{failed ? "Couldn't delete it. Is Ultron still running?" : `Delete “${title}”? This can't be undone.`}</p>
          <button
            className="jv-chat-danger"
            onClick={() => void onDelete().then((ok) => (ok ? setView('bar') : setFailed(true)))}
          >
            {failed ? 'Try again' : 'Delete'}
          </button>
          <button autoFocus onClick={() => setView('bar')}>Cancel</button>
        </div>
      )}
    </div>
  );
}
