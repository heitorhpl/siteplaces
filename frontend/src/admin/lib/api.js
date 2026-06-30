import axios from "axios";

const BASE = `${process.env.REACT_APP_BACKEND_URL}/api`;

export const api = axios.create({
  baseURL: BASE,
  withCredentials: true,
});

// Attach bearer token from localStorage as a fallback (some browsers block 3rd-party cookies)
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("places_admin_token");
  if (token && !config.headers.Authorization) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const API_BASE = BASE;
