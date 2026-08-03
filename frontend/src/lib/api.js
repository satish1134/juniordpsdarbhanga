import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
export const API = `${BACKEND_URL}/api`;

// Cookies are sent automatically with every request via withCredentials
const api = axios.create({ baseURL: API, withCredentials: true });

export default api;

// public helpers
export const submitEnquiry = (payload) => api.post("/enquiries", payload);
export const fetchNews = () => api.get("/news");
export const fetchContent = () => api.get("/content");

// admin
export const adminLogin = (username, password) => api.post("/admin/login", { username, password });
export const adminLogout = () => api.post("/admin/logout");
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
export const sendTestEnquiryEmail = () => api.post("/enquiries/test-email");
