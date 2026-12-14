# Google Calendar - setup

With Google Calendar connected, the assistant offers customers only the times that are free in the owner's
calendar, checks the time again right before booking, and adds every booking to the calendar
(service, name, phone and a link to the chat). Cancelling a booking in Nova removes the event.
If Google does not answer, the booking is still saved in Nova and the owner gets the email as usual.

Nova sees only busy / free times of the owner's calendar, never the titles of their own events.

Every business connects its own calendar with one button (Dashboard → Integrations).
You, the Nova operator, set up **one** Google OAuth client for the whole platform, once.

## 1. The OAuth client (free, about 10 minutes)

1. https://console.cloud.google.com → create a project, e.g. **Nova**.
2. **APIs & Services → Library** → find **Google Calendar API** → **Enable**.
3. **Google Auth Platform** (OAuth consent screen):
   - **Branding:** app name *Nova*, your support email.
   - **Audience:** *External*. While the app is in **Testing**, add the Gmail addresses that may connect
     under **Test users** (yours and your pilot businesses', up to 100).
   - **Data access → Add scopes:** `.../auth/calendar.events` and `.../auth/calendar.events.freebusy`.
4. **Clients → Create client** → type **Web application**. Under **Authorized redirect URIs** add:
   - `http://localhost:8000/api/integrations/google/callback` (local)
   - `https://<your API address>/api/integrations/google/callback` (the real server, later)
5. Copy the **Client ID** and **Client secret** into `Backend/.env`:
   ```
   GOOGLE_CLIENT_ID=....apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=...
   BACKEND_URL=http://localhost:8000
   ```
   `BACKEND_URL` must be exactly the address of the redirect URI above, without `/api/...`.
6. Restart the backend. Dashboard → **Integrations** → **Connect Google Calendar**.

## 2. Testing mode limits

- Only the **test users** you added can connect.
- Google **ends the connection after 7 days** in Testing mode: the owner sees an error on the
  Integrations page and presses **Connect again**. This is a Google rule for apps in Testing.

## 3. For real customers

**Google Auth Platform → Audience → Publish app**, then Google's **verification**
(`calendar.events` is a "sensitive" scope). Google asks for:
- a home page and a **privacy policy** page on your own domain (verified in Google Search Console),
- a short video showing how Nova uses the calendar (the Connect button, a booking appearing in the calendar),
- why each scope is needed: *freebusy* - to offer customers only free times; *events* - to add the bookings.

It usually takes from a few days to a few weeks. After it, any Google user can connect and the 7-day limit is gone.
