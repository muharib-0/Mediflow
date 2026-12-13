// One deploy serves every customer. /c/<slug>/... is that clinic's app (patients,
// doctors, its admin); everything else is Mediflow's own pages: the provider
// panel and /setup, where a new customer redeems their setup code.
const match = window.location.pathname.match(/^\/c\/([a-z0-9-]+)(?=\/|$)/);

export const CLINIC_SLUG = match ? match[1] : null;
// React Router's basename: inside a clinic, '/doctors' means '/c/<slug>/doctors'.
export const BASENAME = CLINIC_SLUG ? `/c/${CLINIC_SLUG}` : '';

export function clinicUrl(slug, path = '/') {
  return `/c/${slug}${path}`;
}
