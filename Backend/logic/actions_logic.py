class SlotTakenError(Exception):
    pass


class ActionsLogic:
    """What the bot does for customers: collected contacts (leads) and booking requests."""

    def __init__(self, dal):
        self.dal = dal

    # ---------- leads ----------

    def save_lead(self, business_id, conversation_id, name, phone, note=None):
        existing = self.dal.get_scalar(
            "SELECT id FROM leads WHERE conversation_id = %s AND phone = %s", (conversation_id, phone)
        )
        if existing:
            return existing["id"]  # the bot asked twice: keep one lead
        return self.dal.execute(
            "INSERT INTO leads (business_id, conversation_id, name, phone, note) VALUES (%s, %s, %s, %s, %s)",
            (business_id, conversation_id, name, phone, note),
        )

    def get_leads(self, business_id):
        return self.dal.get_table(
            "SELECT id, conversation_id, name, phone, note, created_at FROM leads "
            "WHERE business_id = %s ORDER BY created_at DESC",
            (business_id,),
        )

    # ---------- bookings ----------

    def book(self, business_id, conversation_id, name, phone, service, starts_at, note=None):
        """Saves a booking request. Raises SlotTakenError if that time is already booked."""
        taken = self.dal.get_scalar(
            "SELECT id, conversation_id FROM bookings "
            "WHERE business_id = %s AND starts_at = %s AND status != 'cancelled'",
            (business_id, starts_at),
        )
        if taken:
            # The model sometimes repeats the same call: this chat already holds the slot
            if taken["conversation_id"] == conversation_id:
                return taken["id"]
            raise SlotTakenError()
        return self.dal.execute(
            "INSERT INTO bookings (business_id, conversation_id, name, phone, service, starts_at, note) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (business_id, conversation_id, name, phone, service, starts_at, note),
        )

    def get_bookings(self, business_id):
        return self.dal.get_table(
            "SELECT id, conversation_id, name, phone, service, starts_at, note, status, created_at "
            "FROM bookings WHERE business_id = %s ORDER BY starts_at DESC",
            (business_id,),
        )

    def set_booking_status(self, business_id, booking_id, status):
        """True if the booking exists in this business."""
        exists = self.dal.get_scalar(
            "SELECT id FROM bookings WHERE id = %s AND business_id = %s", (booking_id, business_id)
        )
        if exists:
            self.dal.execute("UPDATE bookings SET status = %s WHERE id = %s", (status, booking_id))
        return bool(exists)
