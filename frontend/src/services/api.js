import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:5000/api';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Add token to requests
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Handle response errors
api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Guest token expired or unknown: drop it and reload to start a new guest session
    if (error.response?.status === 401 && !error.config?.url?.startsWith('/auth/')) {
      localStorage.removeItem('token');
      window.location.reload();
    }
    return Promise.reject(error);
  }
);

export const authAPI = {
  guest: () => api.post('/auth/guest'),
  register: (data) => api.post('/auth/register', data),
  login: (data) => api.post('/auth/login', data),
  getProfile: () => api.get('/auth/profile'),
  updateProfile: (data) => api.put('/auth/profile', data),
};

/**
 * Send a chat message and receive the reply as it is written (Server-Sent Events).
 * onDelta(text) gets each new piece; resolves with the final payload (same as /chat).
 * Errors look like axios errors ({ response: { status, data } }) so callers handle both alike.
 */
const streamMessage = async (data, { onDelta, signal } = {}) => {
  const token = localStorage.getItem('token');
  const res = await fetch(`${API_BASE_URL}/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(data),
    signal,
  });

  if (!res.ok || !res.body) {
    let body = {};
    try { body = await res.json(); } catch (e) { /* not JSON */ }
    if (res.status === 401) {
      localStorage.removeItem('token');
      window.location.reload();
    }
    const error = new Error(body.error || `Request failed (${res.status})`);
    error.response = { status: res.status, data: body };
    throw error;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let final = null;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let end;
    while ((end = buffer.indexOf('\n\n')) !== -1) {
      const block = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);
      let event = 'message';
      let payload = '';
      block.split('\n').forEach((line) => {
        if (line.startsWith('event:')) event = line.slice(6).trim();
        else if (line.startsWith('data:')) payload += line.slice(5).trim();
      });
      if (!payload) continue;
      const parsed = JSON.parse(payload);
      if (event === 'delta') onDelta?.(parsed.text);
      else if (event === 'done') final = parsed;
    }
  }
  if (!final) {
    const error = new Error('The reply was interrupted');
    error.partial = true;
    throw error;
  }
  return final;
};

export const chatAPI = {
  sendMessage: (data) => api.post('/chat', data),
  streamMessage,
  updateSession: (sessionId, data) => api.patch(`/chat/sessions/${encodeURIComponent(sessionId)}`, data),
  sendFeedback: (messageId, value) => api.post(`/chat/messages/${messageId}/feedback`, { value }),
  getSessions: () => api.get('/chat/sessions'),
  getMessages: (sessionId) => api.get(`/chat/sessions/${encodeURIComponent(sessionId)}/messages`),
  deleteSession: (sessionId) => api.delete(`/chat/sessions/${encodeURIComponent(sessionId)}`),
  clearHistory: () => api.delete('/chat/sessions'),
  getBanks: () => api.get('/banks'),
  searchLocations: (data) => api.post('/search-locations', data),
};

export const toolsAPI = {
  compareOptions: () => api.get('/compare/options'),
  compare: (data) => api.post('/compare', data),
  scamCheck: (data) => api.post('/scam-check', data),
  uploadDocument: (file) => {
    const form = new FormData();
    form.append('file', file);
    return api.post('/documents', form, { headers: { 'Content-Type': 'multipart/form-data' } });
  },
  deleteDocument: (id) => api.delete(`/documents/${encodeURIComponent(id)}`),
};

export const updatesAPI = {
  getUpdates: (params) => api.get('/updates', { params }),
  getCategories: () => api.get('/updates/categories'),
};

export default api;
