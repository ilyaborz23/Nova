import { api } from "./api";

// The owner's dashboard (needs login)
class BusinessService {
  // Email + password -> { token, business } for an owner,
  // or { mfa_token, mfa: "setup" | "verify" } for a Nova admin (two-factor login comes next)
  async register(email, password, businessName) {
    const response = await api.post("/auth/register", { email, password, business_name: businessName });
    return response.data;
  }

  async login(email, password) {
    const response = await api.post("/auth/login", { email, password });
    return response.data;
  }

  // Admins' two-factor login, with the short mfa token from the password step
  async twoFactorSetup(mfaToken) {
    return (await api.post("/auth/2fa/setup", null, mfaHeader(mfaToken))).data; // { secret, otpauth_uri, qr_svg }
  }

  async twoFactorEnable(mfaToken, code) {
    return (await api.post("/auth/2fa/enable", { code }, mfaHeader(mfaToken))).data; // { token, business, recovery_codes }
  }

  async twoFactorVerify(mfaToken, { code, recoveryCode }) {
    const body = recoveryCode ? { recovery_code: recoveryCode } : { code };
    return (await api.post("/auth/2fa/verify", body, mfaHeader(mfaToken))).data; // { token, business, recovery_codes_left }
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

function mfaHeader(mfaToken) {
  return { headers: { Authorization: `Bearer ${mfaToken}` } };
}

export const businessService = new BusinessService();

// "2026-12-07T11:00:00" -> "Dec 7, 2026, 11:00 AM" (the wall-clock time, as saved)
export function formatDate(value) {
  return value ? new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "";
}
