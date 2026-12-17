class SlotTakenError(Exception):
    pass


class ActionsLogic:
    """What the bot does for customers: collected contacts (leads) and bookings."""

    def __init__(self, dal):
        self.dal = dal

    def _mark_interested(self, conversation_id):
        """A lead or a booking: a new chat becomes "interested" in the inbox (the owner's own status stays)."""
        if conversation_id:
            self.dal.execute(
                "UPDATE conversations SET status = 'interested' WHERE id = %s AND status = 'new'", (conversation_id,)
            )

    # ---------- leads ----------

    def save_lead(self, business_id, conversation_id, name, phone, note=None):
        """(lead id, True if it is a new lead). The owner is notified only about new ones."""
        existing = self.dal.get_scalar(
            "SELECT id FROM leads WHERE conversation_id = %s AND phone = %s", (conversation_id, phone)
        )
        if existing:
            return existing["id"], False  # the bot asked twice: keep one lead
        lead_id = self.dal.execute(
            "INSERT INTO leads (business_id, conversation_id, name, phone, note) VALUES (%s, %s, %s, %s, %s)",
            (business_id, conversation_id, name, phone, note),
        )
        self._mark_interested(conversation_id)
        return lead_id, True

    def get_leads(self, business_id):
        return self.dal.get_table(
            "SELECT id, conversation_id, name, phone, note, created_at FROM leads "
            "WHERE business_id = %s ORDER BY created_at DESC",
            (business_id,),
        )

    # ---------- bookings ----------

    def upcoming_booking(self, business_id, conversation_id, now):
        """This chat's next booking that is not cancelled and has not started yet, or None."""
        return self.dal.get_scalar(
            "SELECT id, service, starts_at, ends_at FROM bookings WHERE business_id = %s AND conversation_id = %s "
            "AND status != 'cancelled' AND starts_at > %s ORDER BY starts_at LIMIT 1",
            (business_id, conversation_id, now),
        )

    def book(self, business_id, conversation_id, name, phone, service, starts_at, ends_at, note=None,
             busy_elsewhere=None, moving_booking_id=None, create_event=None):
        """Saves a booking, confirmed at once: (booking id, True if it is new).
        Raises SlotTakenError if the time overlaps a booking that is not cancelled, or if
        `busy_elsewhere()` (the owner's calendar) says it is busy.

        `moving_booking_id`: the customer's booking that this one replaces (a new time): it does not count as taken.

        Bookings of one business are made one at a time: the business row is locked until the
        booking is saved, so two chats asking for the same time at the same moment cannot both
        see it free. Other businesses do not wait."""
        def check_slot(locked=False):
            taken = self.dal.get_scalar(
                "SELECT id, conversation_id, starts_at FROM bookings "
                "WHERE business_id = %s AND status != 'cancelled' AND starts_at < %s AND ends_at > %s AND id != %s "
                "ORDER BY starts_at LIMIT 1",
                (business_id, ends_at, starts_at, moving_booking_id or 0),
            )
            if taken:
                # The model sometimes repeats the same call: this chat already holds this exact time
                if taken["conversation_id"] == conversation_id and taken["starts_at"] == starts_at:
                    return taken["id"], False
                raise SlotTakenError()
            if locked and moving_booking_id:
                current = self.dal.get_scalar(
                    "SELECT id FROM bookings WHERE id = %s AND business_id = %s AND conversation_id = %s "
                    "AND status != 'cancelled' FOR UPDATE", (moving_booking_id, business_id, conversation_id))
                if not current:
                    raise SlotTakenError()

        # Avoid remote calls for duplicates. Recheck after network I/O under the business lock.
        if busy_elsewhere or create_event:
            duplicate = check_slot()
            if duplicate:
                return duplicate
            if busy_elsewhere and busy_elsewhere():
                raise SlotTakenError()
        event_id = create_event() if create_event else None
        with self.dal.transaction():
            self.dal.get_scalar("SELECT id FROM businesses WHERE id = %s FOR UPDATE", (business_id,))
            duplicate = check_slot(locked=True)
            if duplicate:
                return duplicate
            if moving_booking_id:
                self.cancel_booking(business_id, moving_booking_id)
            booking_id = self.dal.execute(
                "INSERT INTO bookings (business_id, conversation_id, name, phone, service, starts_at, ends_at, note, status) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'confirmed')",
                (business_id, conversation_id, name, phone, service, starts_at, ends_at, note),
            )
            self._mark_interested(conversation_id)
            if event_id:
                self.set_calendar_event(booking_id, event_id)
            return booking_id, True

    def bookings_on(self, business_id, day):
        """(start, end) of the day's bookings that are not cancelled."""
        return [(r["starts_at"], r["ends_at"]) for r in self.dal.get_table(
            "SELECT starts_at, ends_at FROM bookings WHERE business_id = %s AND status != 'cancelled' "
            "AND starts_at < %s + INTERVAL 1 DAY AND ends_at > %s ORDER BY starts_at",
            (business_id, day, day),
        )]

    def set_calendar_event(self, booking_id, event_id):
        self.dal.execute("UPDATE bookings SET calendar_event_id = %s WHERE id = %s", (event_id, booking_id))

    def get_bookings(self, business_id):
        return self.dal.get_table(
            "SELECT id, conversation_id, name, phone, service, starts_at, ends_at, note, status, created_at, "
            "(calendar_event_id IS NOT NULL) AS in_calendar FROM bookings WHERE business_id = %s ORDER BY starts_at DESC",
            (business_id,),
        )

    def get_booking(self, business_id, booking_id):
        return self.dal.get_scalar(
            "SELECT id, conversation_id, name, phone, service, starts_at, status FROM bookings "
            "WHERE id = %s AND business_id = %s", (booking_id, business_id))

    def cancel_booking(self, business_id, booking_id):
        """True only for the call that cancelled it: the customer must not be told twice."""
        return self.dal.execute("UPDATE bookings SET status = 'cancelled' WHERE id = %s AND business_id = %s "
                                "AND status != 'cancelled'", (booking_id, business_id)) > 0

    def set_booking_status(self, business_id, booking_id, status):
        """A stale dashboard request must never restore a cancelled or moved appointment."""
        with self.dal.transaction():
            row = self.dal.get_scalar(
                "SELECT status FROM bookings WHERE id = %s AND business_id = %s FOR UPDATE",
                (booking_id, business_id))
            if not row or row["status"] == "cancelled":
                return False
            self.dal.execute("UPDATE bookings SET status = %s WHERE id = %s", (status, booking_id))
            return True
