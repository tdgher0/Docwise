/** Shared API address and URL builder for the workspace feature. */
const configuredApiUrl = process.env.NEXT_PUBLIC_API_URL;

// No API URL is configured in the GitHub Pages build. Local development keeps
// its convenient localhost default, but a static host cannot run the API.
export const API_BASE_URL = (
  configuredApiUrl === undefined ? "http://127.0.0.1:8000" : configuredApiUrl
).replace(/\/$/, "");
export const API_CONFIGURED = API_BASE_URL.length > 0;

export function apiUrl(path: string): string {
  return `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
}

