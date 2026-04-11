import axios from "axios";

const API_BASE = import.meta.env.VITE_API_URL || "/api/v1";
const DEV_MODE = !import.meta.env.VITE_CLERK_PUBLISHABLE_KEY?.startsWith("pk_");

const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
  // In dev mode, send a dummy bearer so the backend auth header check passes
  headers: DEV_MODE ? { Authorization: "Bearer dev-token" } : {},
});

// Inject real Clerk JWT on every request (production only)
apiClient.interceptors.request.use(async (config) => {
  if (!DEV_MODE) {
    try {
      const { Clerk } = window;
      if (Clerk?.session) {
        const token = await Clerk.session.getToken();
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
      }
    } catch {
      // Not authenticated — let request proceed (public endpoints)
    }
  }
  return config;
});

// Global error interceptor — only redirect to login in production
apiClient.interceptors.response.use(
  (resp) => resp,
  (error) => {
    if (!DEV_MODE && error.response?.status === 401) {
      window.location.href = "/login";
    }
    return Promise.reject(error);
  }
);

export default apiClient;
