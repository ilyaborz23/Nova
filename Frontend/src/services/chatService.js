import { api } from "./api";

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

  async getMessages(slug, conversationId) {
    const response = await api.get(`/public/${slug}/conversations/${conversationId}/messages`);
    return response.data;
  }

  async sendMessage(slug, conversationId, content) {
    const response = await api.post(`/public/${slug}/conversations/${conversationId}/messages`, { content });
    return response.data; // { user_message, assistant_message }
  }
}

export const chatService = new ChatService();
