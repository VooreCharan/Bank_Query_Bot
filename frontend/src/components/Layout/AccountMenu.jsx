import React, { useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { FaSignInAlt, FaSignOutAlt, FaUserPlus, FaChevronDown } from 'react-icons/fa';
import { toast } from 'react-toastify';
import { useAuth } from '../../context/AuthContext';

// Guests see "Sign in"; signed-in users get an avatar with a small menu.
const AccountMenu = () => {
  const { user, isGuest, openAuth, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const onClick = (e) => !ref.current?.contains(e.target) && setOpen(false);
    const onKey = (e) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', onClick);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onClick);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  if (isGuest) {
    return (
      <motion.button
        className="signin-btn"
        onClick={() => openAuth('login')}
        whileHover={{ scale: 1.05, y: -1 }}
        whileTap={{ scale: 0.95 }}
      >
        <FaSignInAlt /> <span>Sign in</span>
      </motion.button>
    );
  }

  const initial = (user.username || '?').trim().charAt(0).toUpperCase();

  const handleLogout = async () => {
    setOpen(false);
    await logout();
    toast.info('Signed out. Your chats are safe in your account.');
  };

  return (
    <div className="account" ref={ref}>
      <button
        className="account-btn"
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="menu"
        aria-expanded={open}
      >
        <span className="avatar">{initial}</span>
        <span className="account-name">{user.username}</span>
        <FaChevronDown className={`account-chevron ${open ? 'open' : ''}`} />
      </button>
      <AnimatePresence>
        {open && (
          <motion.div
            className="account-menu"
            role="menu"
            initial={{ opacity: 0, y: -10, rotateX: -25, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, rotateX: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, rotateX: -15, scale: 0.97 }}
            transition={{ type: 'spring', stiffness: 260, damping: 22 }}
          >
            <div className="account-info">
              <span className="avatar large">{initial}</span>
              <div>
                <strong>{user.username}</strong>
                <small>{user.email}</small>
              </div>
            </div>
            <button role="menuitem" className="account-item danger" onClick={handleLogout}>
              <FaSignOutAlt /> Sign out
            </button>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

export const CreateAccountLink = () => {
  const { openAuth } = useAuth();
  return (
    <button className="history-cta" onClick={() => openAuth('register')}>
      <FaUserPlus /> Create a free account
    </button>
  );
};

export default AccountMenu;
