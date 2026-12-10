import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  FaPlus, FaSearch, FaTrashAlt, FaCommentDots, FaTimes, FaHistory, FaCheck, FaThumbtack, FaPen,
} from 'react-icons/fa';
import { toast } from 'react-toastify';
import { chatAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { CreateAccountLink } from '../Layout/AccountMenu';

const DAY = 24 * 60 * 60 * 1000;

// Today / Yesterday / Previous 7 days / Previous 30 days / Older
const groupLabel = (iso) => {
  const date = new Date(iso);
  const startOfToday = new Date();
  startOfToday.setHours(0, 0, 0, 0);
  const diff = startOfToday - date;
  if (diff <= 0) return 'Today';
  if (diff <= DAY) return 'Yesterday';
  if (diff <= 7 * DAY) return 'Previous 7 days';
  if (diff <= 30 * DAY) return 'Previous 30 days';
  return 'Older';
};

const timeLabel = (iso) => {
  const date = new Date(iso);
  const today = new Date();
  return date.toDateString() === today.toDateString()
    ? date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
    : date.toLocaleDateString([], { day: 'numeric', month: 'short' });
};

const ChatHistory = ({ activeId, refreshKey, onSelect, onNewChat, onDeleted, open, onClose }) => {
  const { user, isGuest } = useAuth();
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState('');
  // Id awaiting a second click to confirm deletion
  const [confirmId, setConfirmId] = useState(null);
  // Chat being renamed, and the name typed so far
  const [editingId, setEditingId] = useState(null);
  const [draft, setDraft] = useState('');
  const editInput = useRef(null);

  useEffect(() => {
    if (editingId) editInput.current?.select();
  }, [editingId]);

  const load = useCallback(async () => {
    try {
      const response = await chatAPI.getSessions();
      setSessions(response.data.sessions || []);
    } catch (err) {
      console.error('Could not load chat history:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  // Reload when a message is sent or the signed-in account changes
  useEffect(() => {
    load();
  }, [load, refreshKey, user?.public_id]);

  useEffect(() => {
    if (!confirmId) return undefined;
    const t = setTimeout(() => setConfirmId(null), 3000);
    return () => clearTimeout(t);
  }, [confirmId]);

  const groups = useMemo(() => {
    const q = query.trim().toLowerCase();
    const filtered = q
      ? sessions.filter((s) => s.title.toLowerCase().includes(q) || (s.bank_name || '').toLowerCase().includes(q))
      : sessions;
    const map = new Map();
    filtered.forEach((s) => {
      const label = s.pinned ? 'Pinned' : groupLabel(s.updated_at);
      if (!map.has(label)) map.set(label, []);
      map.get(label).push(s);
    });
    return [...map.entries()];
  }, [sessions, query]);

  const patchSession = async (id, changes, errorText) => {
    const previous = sessions;
    setSessions((list) => {
      const next = list.map((s) => (s.session_id === id ? { ...s, ...changes } : s));
      // Pinned chats first, then most recent
      return [...next].sort((a, b) => (b.pinned - a.pinned) || (new Date(b.updated_at) - new Date(a.updated_at)));
    });
    try {
      const body = {};
      if ('pinned' in changes) body.pinned = changes.pinned;
      if ('title' in changes) body.title = changes.custom_title ? changes.title : '';
      await chatAPI.updateSession(id, body);
      if ('title' in changes && !changes.custom_title) load(); // get the automatic name back
    } catch (err) {
      setSessions(previous);
      toast.error(errorText);
    }
  };

  const togglePin = (e, s) => {
    e.stopPropagation();
    patchSession(s.session_id, { pinned: !s.pinned }, 'Could not pin that chat');
  };

  const startRename = (e, s) => {
    e.stopPropagation();
    setConfirmId(null);
    setEditingId(s.session_id);
    setDraft(s.title.replace(/…$/, ''));
  };

  const finishRename = (save) => {
    const id = editingId;
    if (!id) return;
    setEditingId(null);
    const current = sessions.find((s) => s.session_id === id);
    const title = draft.replace(/\s+/g, ' ').trim().slice(0, 80);
    if (!save || !current || title === current.title) return;
    patchSession(id, { title, custom_title: Boolean(title) }, 'Could not rename that chat');
  };

  const handleDelete = async (e, id) => {
    e.stopPropagation();
    if (confirmId !== id) {
      setConfirmId(id);
      return;
    }
    setConfirmId(null);
    const previous = sessions;
    setSessions((list) => list.filter((s) => s.session_id !== id));
    try {
      await chatAPI.deleteSession(id);
      onDeleted?.(id);
    } catch (err) {
      setSessions(previous);
      toast.error('Could not delete that chat');
    }
  };

  return (
    <>
      <AnimatePresence>
        {open && (
          <motion.div
            className="history-backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
          />
        )}
      </AnimatePresence>

      <aside className={`chat-history ${open ? 'open' : ''}`} aria-label="Chat history">
        <div className="history-top">
          <div className="history-title">
            <FaHistory /> History
            <button className="history-close" onClick={onClose} aria-label="Close history">
              <FaTimes />
            </button>
          </div>
          <motion.button
            className="new-chat-btn"
            onClick={onNewChat}
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.97 }}
          >
            <FaPlus /> New chat
          </motion.button>
          {sessions.length > 4 && (
            <label className="history-search">
              <FaSearch />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search chats"
                aria-label="Search chats"
              />
            </label>
          )}
        </div>

        <div className="history-list">
          {loading && [0, 1, 2, 3].map((i) => <div key={i} className="history-skeleton" />)}

          {!loading && sessions.length === 0 && (
            <div className="history-empty">
              <FaCommentDots />
              <p>Your conversations will appear here.</p>
            </div>
          )}

          {!loading && sessions.length > 0 && groups.length === 0 && (
            <div className="history-empty"><p>No chats match “{query}”.</p></div>
          )}

          {groups.map(([label, items]) => (
            <div key={label} className="history-group">
              <h4>{label}</h4>
              <AnimatePresence initial={false}>
                {items.map((s) => (
                  <motion.div
                    key={s.session_id}
                    layout
                    initial={{ opacity: 0, x: -16 }}
                    animate={{ opacity: 1, x: 0 }}
                    exit={{ opacity: 0, x: -30, height: 0, marginBottom: 0 }}
                    className={`history-item ${s.session_id === activeId ? 'active' : ''} ${editingId === s.session_id ? 'editing' : ''}`}
                    onClick={() => editingId !== s.session_id && onSelect(s)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => e.target === e.currentTarget && (e.key === 'Enter' || e.key === ' ') && onSelect(s)}
                    title={s.title}
                  >
                    {editingId === s.session_id ? (
                      <input
                        ref={editInput}
                        className="history-rename"
                        value={draft}
                        maxLength={80}
                        onChange={(e) => setDraft(e.target.value)}
                        onClick={(e) => e.stopPropagation()}
                        onKeyDown={(e) => {
                          e.stopPropagation();
                          if (e.key === 'Enter') finishRename(true);
                          if (e.key === 'Escape') finishRename(false);
                        }}
                        onBlur={() => finishRename(true)}
                        aria-label="Chat name"
                        placeholder="Chat name"
                      />
                    ) : (
                      <div className="history-item-text">
                        <span className="history-item-title">
                          {s.pinned && <FaThumbtack className="history-pin-mark" aria-label="Pinned" />}
                          {s.title}
                        </span>
                        <span className="history-item-meta">
                          {s.bank_name && <span className="history-bank">{s.bank_name}</span>}
                          <span>{timeLabel(s.updated_at)}</span>
                        </span>
                      </div>
                    )}
                    {editingId !== s.session_id && (
                      <div className="history-item-actions">
                        <button
                          className={`history-action ${s.pinned ? 'on' : ''}`}
                          onClick={(e) => togglePin(e, s)}
                          aria-label={s.pinned ? 'Unpin chat' : 'Pin chat'}
                          title={s.pinned ? 'Unpin' : 'Pin to top'}
                        >
                          <FaThumbtack />
                        </button>
                        <button
                          className="history-action"
                          onClick={(e) => startRename(e, s)}
                          aria-label="Rename chat"
                          title="Rename"
                        >
                          <FaPen />
                        </button>
                        <button
                          className={`history-delete ${confirmId === s.session_id ? 'confirm' : ''}`}
                          onClick={(e) => handleDelete(e, s.session_id)}
                          aria-label={confirmId === s.session_id ? 'Click again to delete' : 'Delete chat'}
                          title={confirmId === s.session_id ? 'Click again to delete' : 'Delete chat'}
                        >
                          {confirmId === s.session_id ? <FaCheck /> : <FaTrashAlt />}
                        </button>
                      </div>
                    )}
                  </motion.div>
                ))}
              </AnimatePresence>
            </div>
          ))}
        </div>

        {isGuest && (
          <div className="history-guest">
            <p>Chats are saved on this device only. Sign up to keep them on every device.</p>
            <CreateAccountLink />
          </div>
        )}
      </aside>
    </>
  );
};

export default ChatHistory;
