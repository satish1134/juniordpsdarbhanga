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
export const adminLogin = (username, password, otp) => api.post("/admin/login", { username, password, otp });
export const adminLogout = () => api.post("/admin/logout");
export const adminMe = () => api.get("/admin/me");
export const twofaStatus = () => api.get("/admin/2fa/status");
export const twofaSetup = () => api.post("/admin/2fa/setup");
export const twofaEnable = (code) => api.post("/admin/2fa/enable", { code });
export const twofaDisable = (code) => api.post("/admin/2fa/disable", { code });
export const changeAdminPassword = (current_password, new_password) => api.post("/admin/password/change", { current_password, new_password });
export const fetchAuditLog = ({ limit = 100, skip = 0, action } = {}) => api.get("/audit-log", { params: { limit, skip, ...(action ? { action } : {}) } });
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
