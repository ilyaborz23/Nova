import { api } from "./api";

// The Nova platform admin panel (admins only)
class AdminService {
  async getStats() {
    return (await api.get("/admin/stats")).data;
  }

  async getBusinesses() {
    return (await api.get("/admin/businesses")).data;
  }

  async setActive(id, isActive) {
    return (await api.patch(`/admin/businesses/${id}`, { is_active: isActive })).data;
  }

  async deleteBusiness(id) {
    await api.delete(`/admin/businesses/${id}`);
  }
}

export const adminService = new AdminService();
