class AdminLogic:
    """The Nova platform admin: every business on the platform, not just one."""

    def __init__(self, dal):
        self.dal = dal

    def get_stats(self):
        """Totals of the whole platform, and how many of them came in the last 7 days."""
        return self.dal.get_scalar(
            "SELECT "
            "(SELECT COUNT(*) FROM businesses) AS businesses, "
            "(SELECT COUNT(*) FROM businesses WHERE is_active = 0) AS blocked, "
            "(SELECT COUNT(*) FROM businesses WHERE created_at >= NOW() - INTERVAL 7 DAY) AS businesses_7d, "
            "(SELECT COUNT(*) FROM conversations) AS conversations, "
            "(SELECT COUNT(*) FROM conversations WHERE created_at >= NOW() - INTERVAL 7 DAY) AS conversations_7d, "
            "(SELECT COUNT(*) FROM messages WHERE role = 'user') AS customer_messages, "
            "(SELECT COUNT(*) FROM messages WHERE role = 'user' AND created_at >= NOW() - INTERVAL 7 DAY) "
            "  AS customer_messages_7d, "
            "(SELECT COUNT(*) FROM leads) AS leads, "
            "(SELECT COUNT(*) FROM bookings) AS bookings, "
            "(SELECT COUNT(*) FROM documents) AS documents"
        )

    def get_businesses(self):
        """Every business with its owner and how much it uses the bot."""
        return self.dal.get_table(
            "SELECT b.id, b.name, b.slug, b.is_active, b.created_at, o.email AS owner_email, o.is_admin, "
            "(SELECT COUNT(*) FROM conversations c WHERE c.business_id = b.id) AS conversations, "
            "(SELECT COUNT(*) FROM messages m JOIN conversations c ON c.id = m.conversation_id "
            "  WHERE c.business_id = b.id AND m.role = 'user') AS customer_messages, "
            "(SELECT MAX(m.created_at) FROM messages m JOIN conversations c ON c.id = m.conversation_id "
            "  WHERE c.business_id = b.id) AS last_activity, "
            "(SELECT COUNT(*) FROM leads l WHERE l.business_id = b.id) AS leads, "
            "(SELECT COUNT(*) FROM bookings k WHERE k.business_id = b.id) AS bookings, "
            "(SELECT COUNT(*) FROM documents d WHERE d.business_id = b.id) AS documents "
            "FROM businesses b JOIN owners o ON o.id = b.owner_id "
            "ORDER BY b.created_at DESC"
        )

    def get_business(self, business_id):
        return self.dal.get_scalar(
            "SELECT b.id, b.name, b.is_active, b.owner_id, o.is_admin FROM businesses b "
            "JOIN owners o ON o.id = b.owner_id WHERE b.id = %s",
            (business_id,),
        )

    def set_active(self, business_id, is_active):
        self.dal.execute("UPDATE businesses SET is_active = %s WHERE id = %s", (int(is_active), business_id))

    def delete_business(self, owner_id):
        """Deletes the owner; their business and all its data go with it (ON DELETE CASCADE)."""
        self.dal.execute("DELETE FROM owners WHERE id = %s", (owner_id,))
