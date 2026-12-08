class SlotTakenError(Exception):
    pass


class ActionsLogic:
    """What the bot does for customers: collected contacts (leads) and booking requests."""

    def __init__(self, dal):
        self.dal = dal

    # ---------- leads ----------

    def save_lead(self, business_id, conversation_id, name, phone, note=None):
        """(lead id, True if it is a new lead). The owner is notified only about new ones."""
        existing = self.dal.get_scalar(
            "SELECT id FROM leads WHERE conversation_id = %s AND phone = %s", (conversation_id, phone)
        )
        if existing:
            return existing["id"], False  # the bot asked twice: keep one lead
        return self.dal.execute(
            "INSERT INTO leads (business_id, conversation_id, name, phone, note) VALUES (%s, %s, %s, %s, %s)",
            (business_id, conversation_id, name, phone, note),
        ), True

    def get_leads(self, business_id):
        return self.dal.get_table(
            "SELECT id, conversation_id, name, phone, note, created_at FROM leads "
            "WHERE business_id = %s ORDER BY created_at DESC",
            (business_id,),
        )

    # ---------- bookings ----------

    def book(self, business_id, conversation_id, name, phone, service, starts_at, note=None):
        """Saves a booking request: (booking id, True if it is new).
        Raises SlotTakenError if that time is already booked."""
        taken = self.dal.get_scalar(
            "SELECT id, conversation_id FROM bookings "
            "WHERE business_id = %s AND starts_at = %s AND status != 'cancelled'",
            (business_id, starts_at),
        )
        if taken:
            # The model sometimes repeats the same call: this chat already holds the slot
            if taken["conversation_id"] == conversation_id:
                return taken["id"], False
            raise SlotTakenError()
        return self.dal.execute(
            "INSERT INTO bookings (business_id, conversation_id, name, phone, service, starts_at, note) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (business_id, conversation_id, name, phone, service, starts_at, note),
        ), True

    def bookings_on(self, business_id, day):
        """Start times of the day's bookings that are not cancelled (when no calendar is connected)."""
        return [r["starts_at"] for r in self.dal.get_table(
            "SELECT starts_at FROM bookings WHERE business_id = %s AND status != 'cancelled' "
            "AND starts_at >= %s AND starts_at < %s + INTERVAL 1 DAY ORDER BY starts_at",
            (business_id, day, day),
        )]

    def set_calendar_event(self, booking_id, event_id):
        self.dal.execute("UPDATE bookings SET calendar_event_id = %s WHERE id = %s", (event_id, booking_id))

    def get_bookings(self, business_id):
        return self.dal.get_table(
            "SELECT id, conversation_id, name, phone, service, starts_at, note, status, created_at, "
            "(calendar_event_id IS NOT NULL) AS in_calendar FROM bookings WHERE business_id = %s ORDER BY starts_at DESC",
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
