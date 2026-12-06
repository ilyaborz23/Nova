import axios from "axios";

// Only the server URL lives here. The Gemini API key stays on the server.
const api = axios.create({ baseURL: `${import.meta.env.VITE_API_URL}/api` });

class ChatService {
  async createConversation() {
    const response = await api.post("/conversations");
    return response.data; // { id, title, created_at }
  }

  async sendMessage(conversationId, content) {
    const response = await api.post(`/conversations/${conversationId}/messages`, { content });
    return response.data; // { user_message, assistant_message }
  }

  getErrorMessage(err) {
    return err.response?.data?.detail?.toString() || err.message || "Something went wrong";
  }
}

export const chatService = new ChatService();
