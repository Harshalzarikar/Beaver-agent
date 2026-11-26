import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_URL
  || (import.meta.env.DEV ? 'http://localhost:8000' : '/api');

function apiKeyHeader() {
  try {
    const raw = localStorage.getItem('beaver_workspace');
    const apiKey = raw ? JSON.parse(raw).apiKey : '';
    return apiKey ? { 'X-API-Key': apiKey } : {};
  } catch {
    return {};
  }
}

const api = axios.create({
  baseURL: API_BASE,
  timeout: 120000,
});

api.interceptors.request.use((config) => {
  config.headers = { ...config.headers, ...apiKeyHeader() };
  return config;
});

api.interceptors.response.use(
  res => res,
  err => {
    if (err.response?.status === 401) {
      window.location.href = '/login';
    }
    return Promise.reject(err);
  }
);

export const checkHealth = () => api.get('/health');

export const processEmail = (emailText, threadId) =>
  api.post('/process', {
    email_text: emailText,
    thread_id: threadId,
  });

export const processEmailStream = async (emailText, threadId, onEvent) => {
  const headers = {
    'Content-Type': 'application/json',
    ...apiKeyHeader(),
  };

  const response = await fetch(`${API_BASE}/process`, {
    method: 'POST',
    headers,
    body: JSON.stringify({ email_text: emailText, thread_id: threadId }),
  });

  if (!response.ok) {
    if (response.status === 401) {
      window.location.href = '/login';
    }
    throw new Error(`API Error: ${response.statusText}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const dataStr = line.substring(6).trim();
          if (dataStr) {
            try {
              const data = JSON.parse(dataStr);
              onEvent(data);
            } catch (err) {
              console.error('SSE parse error', err);
            }
          }
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
};

export default api;
