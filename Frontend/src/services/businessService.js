import { api } from "./api";

// The owner's dashboard (needs login)
class BusinessService {
  // Sign-up step 1: what Nova understood from the site (no account needed)
  async sitePreview(url, language) {
    return (await api.post("/auth/site-preview", { url, language })).data;
  }

  // Email + password -> { token, business } for an owner,
  // or { mfa_token, mfa: "setup" | "verify" } for a Nova admin (two-factor login comes next)
  // plan: "social" or "start" from the pricing section (14 days free); null = start
  async register(email, password, businessName, plan = null) {
    const response = await api.post("/auth/register", { email, password, business_name: businessName, plan });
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

  // Owner notifications: { email: bool, whatsapp: bool } - which channels the server is set up for
  async getNotificationChannels() {
    return (await api.get("/business/notifications/channels")).data;
  }

  // { email, whatsapp }: "sent", "off" or the error text
  async sendTestNotification() {
    return (await api.post("/business/notifications/test")).data;
  }

  // Integrations: { google_calendar: {...}, webhook: {...}, instagram: {...}, whatsapp: {...} }
  async getIntegrations() {
    return (await api.get("/business/integrations")).data;
  }

  // The Google page where the owner allows access to their calendar
  async startGoogleCalendar() {
    return (await api.post("/business/integrations/google/start")).data.url;
  }

  async disconnectGoogleCalendar() {
    await api.delete("/business/integrations/google");
  }

  // The Instagram page where the owner lets Nova answer their messages
  async startInstagram() {
    return (await api.post("/business/integrations/instagram/start")).data.url;
  }

  // What Meta's window gave: { code, account_id, phone_number_id, in_phone_app }
  async connectWhatsApp(values) {
    return (await api.post("/business/integrations/whatsapp/connect", values)).data;
  }

  // "instagram" or "whatsapp"
  async disconnectChannel(channel) {
    await api.delete(`/business/integrations/${channel}`);
  }

  async saveWebhook(url) {
    return (await api.put("/business/integrations/webhook", { url })).data;
  }

  async deleteWebhook() {
    await api.delete("/business/integrations/webhook");
  }

  // The address Nova asks for the CRM's busy times: { busy_tomorrow: 3 } if it answers correctly
  async saveAvailability(url) {
    return (await api.put("/business/integrations/availability", { url })).data;
  }

  async deleteAvailability() {
    await api.delete("/business/integrations/availability");
  }

  async testWebhook() {
    return (await api.post("/business/integrations/webhook/test")).data;
  }

  // "Learn from your website": starts reading the site; then poll getSiteImport()
  async startSiteImport(url, goal) {
    return (await api.post("/business/site-import", { url, goal: goal || null })).data;
  }

  // The latest import: { status, step, progress, pages, result, error } or null
  async getSiteImport() {
    return (await api.get("/business/site-import")).data;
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

  // The catalog the bot shows in the chat: { items, total }
  async getProducts(offset = 0, limit = 50) {
    return (await api.get("/business/products", { params: { offset, limit } })).data;
  }

  // From the business's Shopify / WooCommerce store: { imported, shop_url, platform }.
  // Any other store is read page by page in the background: { job }
  async importStore(shopUrl) {
    return (await api.post("/business/products/store", { shop_url: shopUrl })).data;
  }

  // The latest page-by-page import: { status, pages_done, pages_total, found, result, error } or null
  async getStoreImport() {
    return (await api.get("/business/products/store/import")).data;
  }

  async stopStoreImport() {
    await api.delete("/business/products/store/import");
  }

  async disconnectStore() {
    await api.delete("/business/products/store");
  }

  // A CSV file (see the template on the Products page): { imported }
  async uploadProducts(file) {
    const form = new FormData();
    form.append("file", file);
    return (await api.post("/business/products/csv", form)).data;
  }

  async deleteProduct(id) {
    await api.delete(`/business/products/${id}`);
  }

  async deleteProducts() {
    await api.delete("/business/products");
  }

  // Customer chats started this month and the monthly limit: { month, conversations, limit }
  async getUsage() {
    return (await api.get("/business/usage")).data;
  }

  // One page of the inbox, newest first (chats waiting for a person on top).
  // view: all | waiting | new | interested | customer | irrelevant; q: a name, a phone or a title
  async getConversations(offset = 0, limit = 50, view = "all", q = "") {
    return (await api.get("/business/conversations", { params: { offset, limit, view, q } })).data;
  }

  // How many chats each inbox tab has: { all, waiting, new, interested, customer, irrelevant }
  async getConversationCounts() {
    return (await api.get("/business/conversations/counts")).data;
  }

  // The side panel: status, notes, the customer's leads and bookings
  async getConversation(id) {
    return (await api.get(`/business/conversations/${id}`)).data;
  }

  // { status } and / or { notes }
  async updateConversation(id, changes) {
    return (await api.patch(`/business/conversations/${id}`, changes)).data;
  }

  // All messages, or only those after the message id `after`
  async getConversationMessages(id, after = 0) {
    return (await api.get(`/business/conversations/${id}/messages`, { params: after ? { after } : {} })).data;
  }

  // The owner answers the customer in their chat (the bot pauses)
  async sendOwnerMessage(id, content) {
    return (await api.post(`/business/conversations/${id}/messages`, { content })).data;
  }

  // The bot answers again
  async releaseConversation(id) {
    return (await api.post(`/business/conversations/${id}/release`)).data;
  }
}

function mfaHeader(mfaToken) {
  return { headers: { Authorization: `Bearer ${mfaToken}` } };
}

export const businessService = new BusinessService();

// "2026-12-07T11:00:00" -> "Dec 7, 2026, 11:00 AM" (the wall-clock time, as saved), in the site's language
// The database writes the time of things that happened (a message, a lead, an upload) in UTC, without a zone:
// read it as UTC. A booking's own time is the business's local time: show it with formatDate as it is.
export const utc = (value) => (value && !/[zZ]|[+-]\d\d:?\d\d$/.test(value) ? `${value}Z` : value);

// When something happened, in the viewer's own time
export function formatTime(value, locale) {
  return formatDate(utc(value), locale);
}

// In the page's language (English dates for an English page, also in a browser set to another language),
// or in the `locale` given (the admin panel is always in English)
export function formatDate(value, locale = document.documentElement.lang === "he" ? "he-IL" : "en-GB") {
  return value ? new Date(value).toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" }) : "";
}
