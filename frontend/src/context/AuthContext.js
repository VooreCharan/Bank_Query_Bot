import React, { createContext, useState, useContext, useEffect, useCallback } from 'react';
import { authAPI } from '../services/api';

const AuthContext = createContext(null);

/*
 * Every visitor starts as an anonymous guest (no sign-in wall), so the bot works
 * immediately. Creating an account upgrades the guest in place and signing in
 * moves this device's guest chats to the account, so no history is lost.
 */
export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  // null when closed, otherwise 'login' or 'register'
  const [authModal, setAuthModal] = useState(null);

  const startGuestSession = useCallback(async () => {
    const response = await authAPI.guest();
    localStorage.setItem('token', response.data.access_token);
    setUser(response.data.user);
  }, []);

  const initSession = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      if (localStorage.getItem('token')) {
        try {
          const response = await authAPI.getProfile();
          setUser(response.data.user);
          return;
        } catch (err) {
          // Expired or unknown token: fall through and start a fresh guest session
          localStorage.removeItem('token');
        }
      }
      await startGuestSession();
    } catch (err) {
      console.error('Error starting session:', err);
      setError('Could not connect to the server. Please try again.');
    } finally {
      setLoading(false);
    }
  }, [startGuestSession]);

  useEffect(() => {
    initSession();
  }, [initSession]);

  const finishAuth = (response) => {
    localStorage.setItem('token', response.data.access_token);
    setUser(response.data.user);
    setAuthModal(null);
    return { success: true, user: response.data.user };
  };

  const authError = (err, fallback) => ({
    success: false,
    error: err.response?.data?.error || (err.response ? fallback : 'Could not reach the server. Check your connection.'),
  });

  const login = async (email, password) => {
    try {
      return finishAuth(await authAPI.login({ email, password }));
    } catch (err) {
      return authError(err, 'Sign in failed. Please try again.');
    }
  };

  const register = async (username, email, password) => {
    try {
      return finishAuth(await authAPI.register({ username, email, password }));
    } catch (err) {
      return authError(err, 'Could not create the account. Please try again.');
    }
  };

  // Sign out: forget the token and continue as a brand-new guest
  const logout = async () => {
    localStorage.removeItem('token');
    try {
      await startGuestSession();
    } catch (err) {
      setError('Could not connect to the server. Please try again.');
    }
  };

  const updateUser = async (data) => {
    try {
      const response = await authAPI.updateProfile(data);
      setUser(response.data.user);
      return { success: true };
    } catch (err) {
      return {
        success: false,
        error: err.response?.data?.error || 'Update failed',
      };
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        error,
        retry: initSession,
        updateUser,
        login,
        register,
        logout,
        isAuthenticated: !!user,
        isGuest: !user || !!user.is_guest,
        authModal,
        openAuth: (mode = 'login') => setAuthModal(mode),
        closeAuth: () => setAuthModal(null),
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return context;
};
