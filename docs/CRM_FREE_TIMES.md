# Free times from a CRM

Before it books, the assistant checks the busy times in Nova, in Google Calendar and in the business's CRM,
whichever are connected. CRMs have different APIs, so Nova asks **one address** that the owner sets on
Dashboard → Integrations → **Free times from your CRM**.

Nova sends (POST, signed like the webhook with `X-Nova-Signature`):

```json
{"event": "availability.check", "sent_at": "...", "business": {"id": 1, "slug": "bella", "name": "Bella"},
 "data": {"from": "2026-12-17T00:00", "to": "2026-12-18T00:00", "timezone": "Asia/Jerusalem"}}
```

The address answers within 10 seconds, with every busy period between `from` and `to` (an empty list = all free):

```json
{"busy": [{"start": "2026-12-17T14:00", "end": "2026-12-17T14:30"}]}
```

Times without an offset are the business's time; times with an offset or `Z` are converted.

If the address does not answer, or answers anything else, the assistant books nothing: it saves the customer as a
lead and the owner sees the error on the Integrations page.

## With Make

1. **Webhooks → Custom webhook**: copy its address.
2. The CRM's module that lists appointments, from `data.from` to `data.to`.
3. An **aggregator** that turns them into a list of `{"start", "end"}`.
4. **Webhooks → Webhook response**: status 200, the JSON above.
5. Turn the scenario on, paste the address into Nova, **Check and save**.

Zapier's webhooks cannot answer with data, so they do not fit here.

## Writing to the CRM

The ordinary webhook sends `booking.created` for every booking and `booking.cancelled` when the owner cancels it or the
customer moves it (the `booking_id` is the same as in `booking.created`): the CRM must free that time.
