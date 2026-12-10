import React, { useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { FaTimes, FaEnvelope, FaLock, FaUser, FaEye, FaEyeSlash, FaShieldAlt } from 'react-icons/fa';
import { toast } from 'react-toastify';
import { useAuth } from '../../context/AuthContext';
import '../../styles/Auth.css';

const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

const passwordStrength = (pw) => {
  let score = 0;
  if (pw.length >= 8) score += 1;
  if (pw.length >= 12) score += 1;
  if (/[a-z]/.test(pw) && /[A-Z]/.test(pw)) score += 1;
  if (/\d/.test(pw)) score += 1;
  if (/[^A-Za-z0-9]/.test(pw)) score += 1;
  return Math.min(score, 4);
};
const STRENGTH_LABELS = ['Too weak', 'Weak', 'Fair', 'Good', 'Strong'];

const Field = ({ icon, error, children }) => (
  <label className={`auth-field ${error ? 'has-error' : ''}`}>
    <span className="auth-field-icon">{icon}</span>
    {children}
  </label>
);

const AuthModal = () => {
  const { authModal, openAuth, closeAuth, login, register, user } = useAuth();
  const mode = authModal || 'login';
  const isRegister = mode === 'register';

  const [form, setForm] = useState({ username: '', email: '', password: '' });
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [touched, setTouched] = useState(false);
  const firstInput = useRef(null);

  // Reset when the modal opens or switches tabs
  useEffect(() => {
    if (!authModal) return;
    setError('');
    setTouched(false);
    setTimeout(() => firstInput.current?.focus(), 120);
  }, [authModal]);

  useEffect(() => {
    if (!authModal) return undefined;
    const onKey = (e) => e.key === 'Escape' && closeAuth();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [authModal, closeAuth]);

  const update = (field) => (e) => {
    setForm((f) => ({ ...f, [field]: e.target.value }));
    setError('');
  };

  const validate = () => {
    const email = form.email.trim();
    if (isRegister && !/^[A-Za-z0-9_.\- ]{3,30}$/.test(form.username.trim())) {
      return 'Name must be 3-30 letters, numbers, spaces, dots, dashes or underscores.';
    }
    if (!EMAIL_RE.test(email)) return 'Please enter a valid email address.';
    if (isRegister) {
      if (form.password.length < 8) return 'Password must be at least 8 characters.';
      if (!/[A-Za-z]/.test(form.password) || !/\d/.test(form.password)) {
        return 'Password must contain at least one letter and one number.';
      }
    } else if (!form.password) {
      return 'Please enter your password.';
    }
    return '';
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setTouched(true);
    const problem = validate();
    if (problem) {
      setError(problem);
      return;
    }
    setSubmitting(true);
    const result = isRegister
      ? await register(form.username.trim(), form.email.trim(), form.password)
      : await login(form.email.trim(), form.password);
    setSubmitting(false);

    if (result.success) {
      setForm({ username: '', email: '', password: '' });
      toast.success(
        isRegister
          ? `Welcome to BankMitra, ${result.user.username}! Your chats are now saved.`
          : `Welcome back, ${result.user.username}!`
      );
    } else {
      setError(result.error);
    }
  };

  const strength = passwordStrength(form.password);

  return (
    <AnimatePresence>
      {authModal && (
        <motion.div
          className="auth-overlay"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onMouseDown={(e) => e.target === e.currentTarget && closeAuth()}
        >
          <motion.div
            className="auth-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="auth-title"
            initial={{ opacity: 0, y: 60, rotateX: 25, scale: 0.92 }}
            animate={{ opacity: 1, y: 0, rotateX: 0, scale: 1 }}
            exit={{ opacity: 0, y: 40, rotateX: -15, scale: 0.95 }}
            transition={{ type: 'spring', stiffness: 140, damping: 18 }}
          >
            <button className="auth-close" onClick={closeAuth} aria-label="Close">
              <FaTimes />
            </button>

            <div className="auth-hero">
              <div className="auth-coin" aria-hidden="true">₹</div>
              <h2 id="auth-title">{isRegister ? 'Create your account' : 'Welcome back'}</h2>
              <p>
                {isRegister
                  ? 'Save your chat history and pick it up on any device.'
                  : 'Sign in to see your saved chats.'}
              </p>
            </div>

            <div className="auth-tabs" role="tablist">
              {['login', 'register'].map((tab) => (
                <button
                  key={tab}
                  role="tab"
                  aria-selected={mode === tab}
                  className={`auth-tab ${mode === tab ? 'active' : ''}`}
                  onClick={() => openAuth(tab)}
                  type="button"
                >
                  <span>{tab === 'login' ? 'Sign in' : 'Create account'}</span>
                </button>
              ))}
            </div>

            <form className="auth-form" onSubmit={handleSubmit} noValidate>
              <AnimatePresence initial={false}>
                {isRegister && (
                  <motion.div
                    key="name"
                    initial={{ opacity: 0, height: 0 }}
                    animate={{ opacity: 1, height: 'auto' }}
                    exit={{ opacity: 0, height: 0 }}
                  >
                    <Field icon={<FaUser />} error={touched && error.startsWith('Name')}>
                      <input
                        ref={isRegister ? firstInput : null}
                        type="text"
                        placeholder="Your name"
                        autoComplete="username"
                        value={form.username}
                        onChange={update('username')}
                        maxLength={30}
                      />
                    </Field>
                  </motion.div>
                )}
              </AnimatePresence>

              <Field icon={<FaEnvelope />} error={touched && error.toLowerCase().includes('email')}>
                <input
                  ref={isRegister ? null : firstInput}
                  type="email"
                  placeholder="Email address"
                  autoComplete="email"
                  value={form.email}
                  onChange={update('email')}
                  maxLength={120}
                />
              </Field>

              <Field icon={<FaLock />} error={touched && error.toLowerCase().includes('password')}>
                <input
                  type={showPassword ? 'text' : 'password'}
                  placeholder={isRegister ? 'Password (8+ characters, letters and numbers)' : 'Password'}
                  autoComplete={isRegister ? 'new-password' : 'current-password'}
                  value={form.password}
                  onChange={update('password')}
                  maxLength={128}
                />
                <button
                  type="button"
                  className="auth-eye"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <FaEyeSlash /> : <FaEye />}
                </button>
              </Field>

              {isRegister && form.password && (
                <div className="auth-strength" data-score={strength}>
                  <div className="auth-strength-bars">
                    {[0, 1, 2, 3].map((i) => (
                      <span key={i} className={i < strength ? 'on' : ''} />
                    ))}
                  </div>
                  <small>{STRENGTH_LABELS[strength]}</small>
                </div>
              )}

              <AnimatePresence>
                {error && (
                  <motion.p
                    className="auth-error"
                    role="alert"
                    initial={{ opacity: 0, y: -6 }}
                    animate={{ opacity: 1, y: 0, x: [0, -6, 6, -3, 0] }}
                    exit={{ opacity: 0 }}
                  >
                    {error}
                  </motion.p>
                )}
              </AnimatePresence>

              <motion.button
                type="submit"
                className="auth-submit"
                disabled={submitting}
                whileHover={{ scale: submitting ? 1 : 1.02 }}
                whileTap={{ scale: 0.98 }}
              >
                {submitting ? <span className="auth-spinner" /> : isRegister ? 'Create account' : 'Sign in'}
              </motion.button>

              {user?.is_guest && (
                <p className="auth-note">
                  <FaShieldAlt />
                  {isRegister
                    ? 'The chats you have already had here will be saved to your new account.'
                    : 'Chats you had as a guest on this device will be added to your account.'}
                </p>
              )}

              <p className="auth-switch">
                {isRegister ? 'Already have an account?' : 'New to BankMitra?'}{' '}
                <button type="button" onClick={() => openAuth(isRegister ? 'login' : 'register')}>
                  {isRegister ? 'Sign in' : 'Create an account'}
                </button>
              </p>
            </form>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};

export default AuthModal;
