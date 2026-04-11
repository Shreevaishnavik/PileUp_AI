import axios from "axios";

const API_BASE = import.meta.env.VITE_API_URL || "/api/v1";

const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
});

// Inject X-Username header on every request from localStorage
apiClient.interceptors.request.use((config) => {
  const username = localStorage.getItem("pileup_username");
  if (username) {
    config.headers["X-Username"] = username;
  }
  return config;
});

// Redirect to login on 401
apiClient.interceptors.response.use(
  (resp) => resp,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem("pileup_username");
      // Only redirect if not already on login page
      if (!window.location.pathname.includes("/login")) {
        window.location.href = "/login";
      }
    }
    return Promise.reject(error);
  }
);

export default apiClient;
