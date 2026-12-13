import { CLINIC_SLUG } from '../tenant';

// Tokens are kept per clinic (and separately for the provider panel): logging
// in to one clinic in this browser doesn't log you out of another, and a
// clinic's token is never sent to a different clinic.
const keysFor = (space) => ({ access: `mediflow.${space}.access`, refresh: `mediflow.${space}.refresh` });
const KEYS = keysFor(CLINIC_SLUG || 'provider');

export function getAccessToken() {
  return localStorage.getItem(KEYS.access);
}

export function getRefreshToken() {
  return localStorage.getItem(KEYS.refresh);
}

export function setTokens({ access, refresh }) {
  if (access) localStorage.setItem(KEYS.access, access);
  if (refresh) localStorage.setItem(KEYS.refresh, refresh);
}

/** Store tokens for another clinic, e.g. right after /setup, before going to /c/<slug>/. */
export function setTokensForClinic(slug, { access, refresh }) {
  const keys = keysFor(slug);
  localStorage.setItem(keys.access, access);
  localStorage.setItem(keys.refresh, refresh);
}

export function clearTokens() {
  localStorage.removeItem(KEYS.access);
  localStorage.removeItem(KEYS.refresh);
}
