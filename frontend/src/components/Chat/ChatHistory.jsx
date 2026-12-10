import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { FaPlus, FaSearch, FaTrashAlt, FaCommentDots, FaTimes, FaHistory, FaCheck } from 'react-icons/fa';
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
      const label = groupLabel(s.updated_at);
      if (!map.has(label)) map.set(label, []);
      map.get(label).push(s);
    });
    return [...map.entries()];
  }, [sessions, query]);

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
                    className={`history-item ${s.session_id === activeId ? 'active' : ''}`}
                    onClick={() => onSelect(s)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onSelect(s)}
                    title={s.title}
                  >
                    <div className="history-item-text">
                      <span className="history-item-title">{s.title}</span>
                      <span className="history-item-meta">
                        {s.bank_name && <span className="history-bank">{s.bank_name}</span>}
                        <span>{timeLabel(s.updated_at)}</span>
                      </span>
                    </div>
                    <button
                      className={`history-delete ${confirmId === s.session_id ? 'confirm' : ''}`}
                      onClick={(e) => handleDelete(e, s.session_id)}
                      aria-label={confirmId === s.session_id ? 'Click again to delete' : 'Delete chat'}
                      title={confirmId === s.session_id ? 'Click again to delete' : 'Delete chat'}
                    >
                      {confirmId === s.session_id ? <FaCheck /> : <FaTrashAlt />}
                    </button>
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
