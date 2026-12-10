import React, { createContext, useState, useContext, useEffect, useCallback } from 'react';
import { authAPI } from '../services/api';

const AuthContext = createContext(null);

// There is no login: every visitor gets an anonymous guest account, created
// automatically and kept in localStorage so chat history survives reloads.
export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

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
        isAuthenticated: !!user,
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
