import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
export const API = `${BACKEND_URL}/api`;

const api = axios.create({ baseURL: API });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("jdps_admin_token");
  if (token) {
    config.headers = config.headers || {};
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export default api;

// public helpers
export const submitEnquiry = (payload) => api.post("/enquiries", payload);
export const fetchNews = () => api.get("/news");
export const fetchContent = () => api.get("/content");

// admin
export const adminLogin = (username, password) => api.post("/admin/login", { username, password });
export const adminMe = () => api.get("/admin/me");
export const listEnquiries = () => api.get("/enquiries");
export const updateEnquiryStatus = (id, status) => api.patch(`/enquiries/${id}`, { status });
export const deleteEnquiry = (id) => api.delete(`/enquiries/${id}`);
export const listAllNews = () => api.get("/news/all");
export const createNews = (payload) => api.post("/news", payload);
export const updateNews = (id, payload) => api.put(`/news/${id}`, payload);
export const deleteNews = (id) => api.delete(`/news/${id}`);
export const updateContent = (section, data) => api.put(`/content/${section}`, { data });
export const resetContent = (section) => api.post(`/content/${section}/reset`);
