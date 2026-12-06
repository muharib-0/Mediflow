import axios from 'axios';
import { BASENAME, CLINIC_SLUG } from '../tenant';
import { clearTokens, getAccessToken, getRefreshToken, setTokens } from './tokenStorage';

// Set VITE_API_BASE_URL in frontend/.env for any non-local backend.
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

/**
 * GET every page of a paginated DRF list (PAGE_SIZE is 20) by following `next`.
 * Reading only `results` of the first response silently dropped everything
 * after item 20 (e.g. a doctor's later slots).
 */
export async function getAllPages(url, config = {}) {
  const items = [];
  let next = url;
  let requestConfig = config;
  while (next) {
    const { data } = await api.get(next, requestConfig);
    if (Array.isArray(data)) return data; // unpaginated endpoint
    items.push(...(data.results ?? []));
    next = data.next; // absolute URL that already includes the query params
    requestConfig = { signal: config.signal };
  }
  return items;
}

api.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  // Which clinic this page belongs to (see hms_project/tenancy.py). The provider
  // panel and /setup send none.
  if (CLINIC_SLUG) {
    config.headers['X-Clinic'] = CLINIC_SLUG;
  }
  return config;
});

let refreshPromise = null;

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const status = error.response?.status;
    const isRefreshRequest = originalRequest?.url?.includes('/api/accounts/login/refresh/');

    if (status !== 401 || originalRequest?._retry || isRefreshRequest) {
      return Promise.reject(error);
    }

    const refresh = getRefreshToken();
    if (!refresh) {
      clearTokens();
      window.dispatchEvent(new Event('auth:logout'));
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    try {
      // ROTATE_REFRESH_TOKENS is enabled: when the backend sends a new refresh
      // token, save it immediately so the next refresh uses the latest token.
      refreshPromise ??= axios.post(`${API_BASE_URL}/api/accounts/login/refresh/`, { refresh });
      const { data } = await refreshPromise;
      refreshPromise = null;

      setTokens({ access: data.access, refresh: data.refresh });
      originalRequest.headers.Authorization = `Bearer ${data.access}`;
      return api(originalRequest);
    } catch (refreshError) {
      refreshPromise = null;
      clearTokens();
      window.dispatchEvent(new Event('auth:logout'));
      window.location.assign(CLINIC_SLUG ? `${BASENAME}/login` : '/provider/login');
      return Promise.reject(refreshError);
    }
  },
);
