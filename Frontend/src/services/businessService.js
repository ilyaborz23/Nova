import { api } from "./api";

// The owner's dashboard (needs login)
class BusinessService {
  async register(email, password, businessName) {
    const response = await api.post("/auth/register", { email, password, business_name: businessName });
    return response.data; // { token, business }
  }

  async login(email, password) {
    const response = await api.post("/auth/login", { email, password });
    return response.data; // { token, business }
  }

  async getBusiness() {
    return (await api.get("/business")).data;
  }

  async updateBusiness(fields) {
    return (await api.put("/business", fields)).data;
  }

  async uploadAvatar(file) {
    const form = new FormData();
    form.append("file", file);
    return (await api.post("/business/avatar", form)).data; // the updated business
  }

  async deleteAvatar() {
    return (await api.delete("/business/avatar")).data;
  }

  async getDocuments() {
    return (await api.get("/business/documents")).data;
  }

  async uploadDocument(file) {
    const form = new FormData();
    form.append("file", file);
    return (await api.post("/business/documents", form)).data;
  }

  async deleteDocument(id) {
    await api.delete(`/business/documents/${id}`);
  }

  async getLeads() {
    return (await api.get("/business/leads")).data;
  }

  async getBookings() {
    return (await api.get("/business/bookings")).data;
  }

  async setBookingStatus(id, status) {
    return (await api.patch(`/business/bookings/${id}`, { status })).data;
  }

  async getConversations() {
    return (await api.get("/business/conversations")).data;
  }

  async getConversationMessages(id) {
    return (await api.get(`/business/conversations/${id}/messages`)).data;
  }
}

export const businessService = new BusinessService();

// "2026-12-07T11:00:00" -> "Dec 7, 2026, 11:00 AM" (the wall-clock time, as saved)
export function formatDate(value) {
  return value ? new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "";
}
