import { api } from "./api";

function browserTimezone() {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || null;
  } catch {
    return null;
  }
}

// The customers' public chat with one business (no login)
class ChatService {
  async getBusiness(slug) {
    const response = await api.get(`/public/${slug}`);
    return response.data; // { slug, name, greeting }
  }

  async createConversation(slug) {
    const response = await api.post(`/public/${slug}/conversations`);
    return response.data; // { id, title, created_at }
  }

  // "Similar items" of a product card: { type: "products", items, currency }
  async getSimilar(slug, productId) {
    const response = await api.get(`/public/${slug}/products/${productId}/similar`);
    return response.data;
  }

  async getMessages(slug, conversationId) {
    const response = await api.get(`/public/${slug}/conversations/${conversationId}/messages`);
    return response.data;
  }

  async sendMessage(slug, conversationId, content) {
    // The customer's time zone: if it differs from the business's, the bot adds their own time in brackets
    const response = await api.post(`/public/${slug}/conversations/${conversationId}/messages`, {
      content,
      timezone: browserTimezone(),
    });
    return response.data; // { user_message, assistant_message (null while a person answers), mode }
  }

  // New messages after `afterId` (e.g. the owner's replies from the dashboard) and who answers now
  async getUpdates(slug, conversationId, afterId) {
    const response = await api.get(`/public/${slug}/conversations/${conversationId}/updates`, {
      params: { after: afterId },
    });
    return response.data; // { mode: "bot" | "human", messages, waiting_seconds, handoff_timeout_seconds }
  }
}

export const chatService = new ChatService();
