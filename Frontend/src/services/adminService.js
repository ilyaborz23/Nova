import { api } from "./api";

// The Nova platform admin panel (admins only)
class AdminService {
  async getAiUsage(days, signal) {
    return (await api.get("/admin/ai-usage", { params: { days }, signal })).data;
  }

  async getStats() {
    return (await api.get("/admin/stats")).data;
  }

  // What the plans bring in a month and the free trials that end soon
  async getBilling() {
    return (await api.get("/admin/billing")).data;
  }

  async getBusinesses() {
    return (await api.get("/admin/businesses")).data;
  }

  async getActivity(days = 30) {
    return (await api.get("/admin/activity", { params: { days } })).data;
  }

  async getBusiness(id) {
    return (await api.get(`/admin/businesses/${id}`)).data;
  }

  async getBusinessActivity(id, days = 30) {
    return (await api.get(`/admin/businesses/${id}/activity`, { params: { days } })).data;
  }

  async getConversationMessages(businessId, conversationId) {
    return (await api.get(`/admin/businesses/${businessId}/conversations/${conversationId}/messages`)).data;
  }

  async setActive(id, isActive) {
    return (await api.patch(`/admin/businesses/${id}`, { is_active: isActive })).data;
  }

  // New customer chats per month; null = the server's default
  async setChatLimit(id, limit) {
    return (await api.put(`/admin/businesses/${id}/chat-limit`, { monthly_chat_limit: limit })).data;
  }

  // trialDays: undefined = keep the trial, 0 = end it, N = N days from now
  // Does not pay (Nova's own chat, a friend): keeps its plan, left out of the money a month
  async setFree(id, isFree) {
    return (await api.put(`/admin/businesses/${id}/free`, { is_free: isFree })).data;
  }

  async setPlan(id, plan, trialDays) {
    return (await api.put(`/admin/businesses/${id}/plan`, { plan, trial_days: trialDays })).data;
  }

  // WhatsApp, connected by hand with the values of Meta's "Try it out" page
  async getWhatsApp(id) {
    return (await api.get(`/admin/businesses/${id}/whatsapp`)).data;
  }

  async setWhatsApp(id, values) {
    return (await api.put(`/admin/businesses/${id}/whatsapp`, values)).data;
  }

  async deleteWhatsApp(id) {
    await api.delete(`/admin/businesses/${id}/whatsapp`);
  }

  async deleteBusiness(id) {
    await api.delete(`/admin/businesses/${id}`);
  }
}

export const adminService = new AdminService();
