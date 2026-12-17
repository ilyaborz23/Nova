# Nova for Business - technical guide

How Nova is built, how to run it, and its REST API. For what Nova does, see the [README](../README.md).

Full Stack Web Developer final project (John Bryce): a platform where any business creates its own AI assistant.
The assistant answers the business's customers on its website, takes facts from the business's own documents (RAG),
collects leads and books appointments. Powered by Google Gemini.

**GitHub:** https://github.com/ilyaborz23/Nova

## Features
**For the business owner (dashboard, login required)**
- Sign-up wizard (`/register`): 1. the website address (+ "what are you looking for?") 2. email, password, business name
  3. Nova reads the site (home page and up to 15 pages of the same site, price lists in PDF, respecting robots.txt),
  Gemini fills the empty settings (description, services and prices, hours, tone, greeting, chat language) and
  the pages + FAQ become a knowledge base document; the owner checks services and hours 4. try the chat.
  Without a site, step 3 is a short form. Each owner has one business.
- Business settings: description, services and prices, working hours, greeting, tone of voice, time zone, chat address.
- Knowledge base: upload `.pdf`, `.txt`, `.md` files (price list, FAQ, policies). The bot answers from them.
- Bookings the bot made, *confirmed* at once; the owner can cancel them (*new* = made before 2026-12-16).
- Leads: customers who left a phone number to be called back.
- Conversations: read every chat between customers and the bot.
- Integrations page:
  - **Google Calendar** (one-button Google login): the bot offers only times that are free in the owner's calendar,
    checks again before booking and adds each booking as an event; cancelling in Nova deletes the event.
    If Google fails, the booking is still taken and the error is shown on the page.
  - **Webhook** to any CRM, directly or through Make: every new or cancelled booking
    is POSTed as JSON, signed with HMAC-SHA256 (see "Webhooks" below).
- Notifications by email and WhatsApp about new leads, new bookings and customers asking for a person,
  with a link to the conversation. The owner picks the address, the number, the events and the language,
  and can send a test. Sent in the background, so the customer never waits; at most 30 per business per hour.
- Chat button and window look: assistant name, brand color, own icon/logo, chat language (English, Hebrew with RTL, Russian), with a live preview.
- "Add to your site": a one-line `<script>` that adds the chat button to any website, and a direct chat link.

**Two-factor login (required for every account)**
- Every owner logs in with email and password and then a 6-digit code from an authenticator app
  (Google / Microsoft Authenticator). A password alone never opens an account.
- Right after sign-up (and at the first login of an older account): scan a QR code, type the first code,
  save 10 one-time recovery codes (shown once). Sessions of accounts without 2FA are refused.
- A code works only once; 5 wrong codes lock the code step for 5 minutes; password tries are limited too.
- Lost phone: log in with a recovery code. Lost both: `python reset_2fa.py <email>` in `Backend/`,
  then scan a new QR code at the next login.

**For the Nova platform admin (`/admin`, admins only)**
- Stat cards: platform totals with a 14-day sparkline and the change against the week before.
- Activity chart: customer messages, conversations, leads, bookings or new businesses per day for 30 days
  (hover or arrow keys for a day, or switch to a table).
- Every business with its owner's email, usage and last activity; search by name, address or email.
- Click a business: its settings, documents, its own activity chart and its latest conversations to read.
- Block a business (its chat stops and the owner cannot log in) or unblock it; delete a business with all its data.
- An admin's own business cannot be blocked or deleted.

**For the business's customers (no login)**
- Chat at `/chat/{slug}` or in the widget on the business's site.
- Answers in the customer's language, only about the business, without invented prices.
- Booking: the bot collects service, date and time, name and phone, repeats the details and books after the customer says "yes".
- The chat is restored after a page reload; **New chat** starts over.

## Stack
| Part | Technology |
|------|------------|
| Database | MySQL 8 |
| Backend | Python, FastAPI (REST API), JWT login (PyJWT + bcrypt) |
| LLM | Google Gemini `gemini-3.5-flash-lite` (answers + function calling), `gemini-embedding-001` (RAG), `google-genai` SDK, server side only |
| RAG | numpy (cosine similarity), pypdf (PDF text) |
| Frontend | React (Vite), React Router, Axios, react-markdown |

## Folders
- `Database/` - `NovaDb.sql`, the schema of the `NovaDB` database (`GeminiDb.sql` is the old single-chat version)
- `Backend/` - FastAPI server, `requirements.txt`, Postman collection (`Nova-Business.postman_collection.json`, uses `sample-faq.txt` and `sample-logo.png`)
- `Frontend/` - React app; `public/widget.js` is the chat button for businesses' sites

## Database design
Database name: `NovaDB`. Every table except `owners` belongs to one business (`business_id`), and every query filters by it,
so one business never sees another's data.

| Table | Purpose |
|-------|---------|
| `owners` | Dashboard users: email, bcrypt password hash, `is_admin` (Nova platform admin) |
| `businesses` | One per owner: name, details for the bot, time zone, `slug` (public chat address), widget look (`bot_name`, `brand_color`, `widget_language`, `avatar` image), `is_active` (0 = blocked by an admin) |
| `documents` | Uploaded knowledge base files |
| `document_chunks` | The files cut into ~1000-character pieces, each with its Gemini embedding (768 float32 numbers) |
| `conversations` | A customer's chat with a business. `id` is a UUID only the customer's browser knows |
| `messages` | One row per message; `role` is `user` (customer) or `assistant` |
| `leads` | Name, phone and request the bot collected |
| `bookings` | Booking requests: service, `starts_at` / `ends_at` (business local time), status |

## How the assistant answers
For each customer message the server:
1. reads the **latest `HISTORY_LIMIT` messages** of the conversation (sliding window, default 20);
2. **RAG:** embeds the customer's last two messages and finds the most similar chunks of the business's documents
   (cosine similarity, top `RAG_TOP_K`, at least `RAG_MIN_SCORE`);
3. builds the system prompt: business details, current date and time in the business's time zone, the found chunks
   and the rules (`Backend/services/assistant_service.py`);
4. calls Gemini with two **tools**: `save_lead(name, phone, note)` and `book_appointment(name, phone, service, date_time, note)`.
   When Gemini calls a tool, the server checks the data (valid phone, future time, free slot) and saves it in MySQL,
   then Gemini writes the answer for the customer. The tools are bound to the current business and conversation,
   so the model cannot write into another business;
5. saves the customer's message and the answer.

Two customers cannot book the same time, and bookings cannot overlap: each booking keeps its end
(`duration_minutes` from the bot, 60 by default). Nova checks external availability and creates the Google event before taking any database locks.
It then locks the business row, rechecks local availability and saves the booking, event ID and any
cancellation of the previous time in one transaction. If the local write fails or another chat wins,
Nova attempts to delete the extra event. A failed calendar request results in a lead for follow-up.
Timeouts or a crash between Google and MySQL may require manual reconciliation.

**Booking hours.** In Settings the owner can turn on exact hours per weekday (`businesses.opening_hours`, JSON).
Then `check_availability` reports the day's hours or that the business is closed, and `book_appointment` refuses
a booking that starts before opening or ends after closing. The free-text "Working hours" is only shown to the bot.

### Limits
- **New customer chats per business per calendar month** (in the business's time zone): `MONTHLY_CHAT_LIMIT`
  (300), or the business's own `businesses.monthly_chat_limit`. Over the limit, starting a chat answers 403
  and the widget says the chat is not available; chats already started continue. The owner is emailed once a month
  when 80% is used and again when the limit is reached, and sees "Customer chats this month: 37 / 300" in the
  dashboard (`GET /api/business/usage`). A Nova admin changes one business's limit in the admin panel
  (business details > Monthly chat limit; `PUT /api/admin/businesses/{id}/chat-limit`).
- **Customer messages per chat:** after `CHAT_MESSAGE_LIMIT` (50) the bot no longer calls Gemini and answers
  with a fixed text asking the customer to start a new chat. The owner can still reply by hand.

## Products in the chat
A business can have a product catalog (Dashboard > Products, table `products`):
- **Import from the online store:** Shopify (`/products.json`) and WooCommerce (`/wp-json/wc/store/v1/products`)
  share their catalog publicly; the owner enters the store's address (`POST /api/business/products/store`).
  Run again to update prices and stock.
- **Any other store** is read page by page in the background (`logic/store_import_logic.py`, table `store_imports`;
  the Products page polls `GET /api/business/products/store/import`). Product pages are found through the sitemap
  (a few pages of each kind are tried first) or through up to 5 category pages the owner enters; the product is read
  from the page's schema.org JSON-LD or Open Graph tags (`services/product_page.py`). robots.txt is respected, 4 pages
  at a time, up to 5,000 products and 45 minutes. Pages that did not open keep their product from the last import.
  Stores without this data, or that block bots: a CSV file (template on the Products page).
- Products are embedded with Gemini in the background after an import; until then they are found by their words.
- The bot gets three tools when the business has products: `offer_choices` (a question with 2-4 answer buttons),
  `search_products` and `show_products` (cards with pictures, prices, "our pick" and why it fits). What a tool shows
  is saved with the assistant message (`messages.cards`, JSON) and described in words in the bot's history.
- **Add to cart** happens on the store's own page: the chat asks `widget.js` (which runs there) to do it.
  Shopify: `/cart/add.js`; WooCommerce: `?wc-ajax=add_to_cart` (simple products; products with sizes open their
  page). Any other store: a product's `cart_url` from the CSV (a link of that store that adds to its cart) is
  opened, only if it is on the same site. Outside the store's site the card links to the product page.
- "Similar items" under a card: `GET /api/public/{slug}/products/{id}/similar` (no Gemini call).
- `businesses.bookings_enabled = 0` (Settings) removes the booking tools and instructions, e.g. for a shop.

## Running locally

### 1. Database
Import `Database/NovaDb.sql` into MySQL (Workbench: *Server > Data Import*, or `mysql -u root -p < Database/NovaDb.sql`).
It creates the empty `NovaDB` database with its tables.
An existing `NovaDB` from an older version is updated with the files in `Database/migrations/`, in order.

### 2. Backend
```bash
cd Backend
python -m venv venv
venv\Scripts\activate          # Windows  (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env         # then fill in .env (see below)
python app.py                  # http://localhost:8000  (Swagger: /docs)
```

Tests (they use the database in `.env`: a local `NovaDB` with every migration; each test makes and deletes its
own business):
```bash
pip install -r requirements-dev.txt
python -m pytest tests
```

`.env` settings:
| Key | Meaning |
|-----|---------|
| `GEMINI_API_KEY` | Gemini API key - get one free at https://aistudio.google.com/apikey |
| `GEMINI_MODEL` | Chat model: `gemini-3.5-flash-lite` |
| `EMBEDDING_MODEL` | Embedding model for RAG: `gemini-embedding-001` |
| `HISTORY_LIMIT` | How many of the latest messages are sent to Gemini as context (default 20) |
| `RAG_TOP_K`, `RAG_MIN_SCORE` | How many document chunks go into the prompt (4) and how similar they must be (0.55) |
| `MAX_UPLOAD_MB` | Largest document upload (5) |
| `CHAT_RATE_LIMIT` | Messages per minute one visitor (IP) may send to the public chat (20) |
| `MONTHLY_CHAT_LIMIT` | New customer chats per business per calendar month (300), unless the business has its own |
| `CHAT_MESSAGE_LIMIT` | Customer messages in one chat that the bot answers (50) |
| `JWT_SECRET` | Random secret, 32+ characters, signs the owners' login tokens: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `JWT_DAYS` | How long a login lasts (7 days) |
| `TOTP_ENCRYPTION_KEY` | Encrypts the two-factor secrets in the DB. Generate once: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Changing it breaks everyone's 2FA (reset them) |
| `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD` | MySQL connection |
| `MYSQL_DATABASE` | `NovaDB` |
| `MYSQL_POOL_SIZE`, `MYSQL_POOL_WAIT` | Connections kept open and shared by the requests (10, at most 32), and seconds a request waits for a free one before answering 503 (10) |
| `FRONTEND_URL` | React app address allowed by CORS (default `http://localhost:5173`); also the dashboard links in notifications |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | Email notifications to owners. Empty `SMTP_HOST` = no emails. Port 587 = STARTTLS, 465 = SSL |
| `BREVO_API_KEY` | Sends those emails through Brevo's HTTPS API instead of SMTP, for hosts that block SMTP (Railway Hobby). `SMTP_FROM` must be a verified sender in Brevo |
| `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_API_VERSION` | WhatsApp notifications to owners through the Meta Cloud API: see [WHATSAPP.md](WHATSAPP.md). Empty = no WhatsApp |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | The Google OAuth client for the Google Calendar integration: see [GOOGLE_CALENDAR.md](GOOGLE_CALENDAR.md). Empty = the Connect button is off |
| `BACKEND_URL` | This API's public address (default `http://localhost:8000`): Google's redirect goes to `BACKEND_URL/api/integrations/google/callback` |
| `NOTIFY_HOURLY_LIMIT` | Most notifications one business gets per hour (30), so the public chat cannot flood an owner |
| `ENABLE_DOCS` | `1` turns on the interactive docs (`/docs`, `/redoc`, `/openapi.json`). Off by default: they map every endpoint, so keep them off in production |
| `TRUSTED_PROXY_COUNT` | Trusted proxies in front of the API (Railway's edge = 1). The rate-limit IP is this many entries from the end of `X-Forwarded-For`; `0` ignores the header. A too-high value lets a visitor fake their IP |

The `.env` file holds the API key and the JWT secret, so it is listed in `.gitignore` and is **not** uploaded to GitHub.
Only `.env.example` (without secrets) is uploaded.

### 3. Frontend
```bash
cd Frontend
npm install
npm run dev                    # http://localhost:5173
```

To open the admin panel, register an owner and make them an admin (from `Backend/`):
```bash
python make_admin.py you@example.com          # --remove takes it away
```
Log out and in again: **Admin** appears in the top menu.

Open http://localhost:5173, click **Get started**, fill in your business, upload a document and open the chat from
**Add to your site**.

## Deploying

Nova is three parts: a MySQL database, the FastAPI backend and the React frontend (static files).

1. **Database:** create a MySQL 8 database and import `Database/NovaDb.sql`
   (an older copy: run the files in `Database/migrations/` in order).
2. **Backend:** on the server, fill in `.env` as in the table above, with these changes:
   - `FRONTEND_URL` and `BACKEND_URL`: the real `https` addresses. CORS allows only `FRONTEND_URL`.
   - `JWT_SECRET` and `TOTP_ENCRYPTION_KEY`: keep the same values as before, or existing 2FA stops working.
   - `SMTP_*`: needed for email notifications (Gmail: an app password). Railway's Hobby plan blocks SMTP:
     there, set `BREVO_API_KEY` and `SMTP_FROM` (a verified Brevo sender) instead.

   Start with one worker by default. For shared rate limits, apply migration 021 on existing databases and set `SHARED_RATE_LIMITS=1` on all instances. Each check opens a separate MySQL connection. Budget for concurrent checks and keep the daily retention job on a single instance when scaling:
   ```bash
   uvicorn app:app --host 0.0.0.0 --port 8000
   ```
   (`python app.py` is for development only: it listens on 127.0.0.1 with auto-reload.)
3. **Frontend:** set `VITE_API_URL` (the backend address) and `VITE_NOVA_CHAT_SLUG` before building,
   then serve `Frontend/dist/`:
   ```bash
   cd Frontend
   npm install
   npm run build
   ```
   The build also writes the Hebrew home page into `dist/index.html` (`scripts/prerender.mjs`), so search engines
   and link previews get its text without JavaScript. The site's address is written in `index.html` (canonical,
   `og:image`), `public/robots.txt` and `public/sitemap.xml`: change it there if the domain changes.

   The host must send every unknown path to `index.html` (single-page app), or links like `/dashboard`
   give 404 on reload. On Netlify: a `_redirects` file with `/* /index.html 200`;
   on Vercel: a rewrite of `/(.*)` to `/index.html`.
4. **Google Calendar** (optional): add `https://<backend>/api/integrations/google/callback`
   as a redirect URI of the OAuth client.
5. **Nova's own chat on the home page:** run `python setup_nova_chat.py <owner email>` against the
   production database, and put the printed address in `VITE_NOVA_CHAT_SLUG`.

## REST API
**Auth**
| Method | Route | Description |
|--------|-------|-------------|
| POST | `/api/auth/register` | `{ email, password, business_name }` → `{ mfa_token, mfa: "setup" }` |
| POST | `/api/auth/login` | `{ email, password }` → `{ mfa_token, mfa: "setup" \| "verify" }` |
| POST | `/api/auth/2fa/setup` | Header: the `mfa_token` → `{ secret, otpauth_uri, qr_svg }` to scan |
| POST | `/api/auth/2fa/enable` | `{ code }` → `{ token, business, recovery_codes }`: 2FA is on, logged in |
| POST | `/api/auth/2fa/verify` | `{ code }` or `{ recovery_code }` → `{ token, business, recovery_codes_left }` |

The `mfa_token` lasts 10 minutes and opens only the `/2fa` routes; the dashboard needs the final `token`.

**Owner dashboard** (header `Authorization: Bearer <token>`)
| Method | Route | Description |
|--------|-------|-------------|
| GET / PUT | `/api/business` | Get / change the business settings (PUT changes only the fields sent) |
| GET | `/api/business/documents` | Knowledge base documents |
| POST | `/api/business/documents` | Upload a file (multipart, field `file`) |
| DELETE | `/api/business/documents/{id}` | Delete a document and its chunks |
| POST | `/api/business/avatar` | Upload the chat icon (multipart, field `file`; PNG, JPEG, WEBP or GIF up to 512 KB) |
| DELETE | `/api/business/avatar` | Back to the default icon |
| GET | `/api/business/leads` | Collected leads |
| GET | `/api/business/bookings` | Bookings |
| PATCH | `/api/business/bookings/{id}` | `{ status: "new" \| "confirmed" \| "cancelled" }` |
| POST | `/api/business/site-import` | `{ url, goal? }` → 202: starts reading the site in the background (5 per hour, one at a time) |
| GET | `/api/business/site-import` | The latest import: `{ status, step, progress, pages, result, error }` or `null` |
| GET | `/api/business/integrations` | Google Calendar and webhook: connected, account, the latest error (and the webhook signing key) |
| POST | `/api/business/integrations/google/start` | → `{ url }`: the Google page where the owner allows access; Google then redirects to `/api/integrations/google/callback` and back to the dashboard |
| DELETE | `/api/business/integrations/google` | Disconnect (Nova's access is also revoked in Google) |
| PUT | `/api/business/integrations/webhook` | `{ url }` (https only, no private addresses): new and cancelled bookings are POSTed there |
| DELETE | `/api/business/integrations/webhook` | Stop sending |
| POST | `/api/business/integrations/webhook/test` | Sends an example booking now; 400 with the reason if it was not delivered |
| GET | `/api/business/notifications/channels` | `{ email, whatsapp }`: which notification channels this server is set up for |
| POST | `/api/business/notifications/test` | Sends a test to the saved email / WhatsApp → `{ email, whatsapp }`: `"sent"`, `"off"` or the error |
| GET | `/api/business/conversations` | Customers' conversations |
| GET | `/api/business/conversations/{id}/messages` | Messages of one conversation |

**Nova admin** (header `Authorization: Bearer <token>` of an owner with `is_admin = 1`; others get 403)
| Method | Route | Description |
|--------|-------|-------------|
| GET | `/api/admin/stats` | Platform totals and the last 7 days |
| GET | `/api/admin/activity?days=30` | Per-day counts of the platform: messages, conversations, leads, bookings, new businesses |
| GET | `/api/admin/businesses` | Every business with its owner and usage |
| GET | `/api/admin/businesses/{id}` | One business: settings, documents, latest conversations, totals |
| GET | `/api/admin/businesses/{id}/activity?days=30` | Per-day counts of one business |
| GET | `/api/admin/businesses/{id}/conversations/{conversation_id}/messages` | Read one of its conversations |
| PATCH | `/api/admin/businesses/{id}` | `{ is_active: false }` blocks, `true` unblocks |
| DELETE | `/api/admin/businesses/{id}` | Delete the business, its owner and all its data |

**Public chat** (no login, rate limited)
| Method | Route | Description |
|--------|-------|-------------|
| GET | `/api/public/{slug}` | Name, greeting, assistant name, color, language, icon URL |
| GET | `/api/public/{slug}/avatar` | The chat icon image |
| POST | `/api/public/{slug}/conversations` | Start a conversation |
| GET | `/api/public/{slug}/conversations/{id}/messages` | Messages of the conversation |
| POST | `/api/public/{slug}/conversations/{id}/messages` | Send `{ "content": "..." }`; returns the customer's message and the bot's reply |

The Postman collection `Backend/Nova-Business.postman_collection.json` runs the whole flow in order: register, settings,
set the widget look and icon, upload a document, a customer asks a question and books, the owner confirms the booking. In Postman set
*Settings > General > Working directory* to the `Backend` folder so the uploads find `sample-faq.txt` and `sample-logo.png`; or run
`postman collection run Nova-Business.postman_collection.json --working-dir .` from `Backend/`.

## Webhooks

Events: `booking.created`, `booking.cancelled`. The question about busy times: docs/CRM_FREE_TIMES.md. Body:
```json
{
  "event": "booking.created",
  "sent_at": "2026-12-08T10:15:00+00:00",
  "business": { "id": 1, "slug": "bella", "name": "Bella" },
  "data": { "booking_id": 42, "name": "Dan", "phone": "052-1234567", "service": "Men's haircut",
            "starts_at": "2026-12-09T17:00", "duration_minutes": 30, "note": null },
  "conversation_url": "https://.../dashboard/conversations?open=..."
}
```
`starts_at` is the business's local time. Headers: `X-Nova-Event` and `X-Nova-Signature: sha256=<hex>`,
the HMAC-SHA256 of the raw body with the business's signing key (Integrations page). To check it:
```python
expected = "sha256=" + hmac.new(key.encode(), raw_body, hashlib.sha256).hexdigest()
ok = hmac.compare_digest(expected, request.headers["X-Nova-Signature"])
```
Sent in the background, once, with a 10-second timeout; a failure is shown on the Integrations page.
Only `https` addresses on the public internet are allowed, and redirects are not followed.

## Adding the chat to a website
```html
<script src="https://YOUR-NOVA-HOST/widget.js" data-business="your-slug" defer></script>
```
The script adds a round button in the business's color with its icon. A click opens the chat window above it in the
bottom corner (full screen on phones); the button turns into ✕. `data-position="left"` puts it on the left.
The chat's look comes from the owner's settings (`businesses.widget_theme`, migration 009): background and
assistant-message colors, corner shape and the button's side. Text colors are picked by contrast, never chosen.
On the tag, `data-position="left|right"` and `data-theme="light|dark"` override the settings (Nova's own site
uses `data-theme` to follow its light/dark switch). A logo on the button sits on the chat's message color.
The main button (`cta_label` + `cta_url`, migration 008) is always shown above the message box.
The chat is an iframe of the Nova app (`/chat/{slug}?embed=1`); it tells the button its color and icon and asks
it to close through `postMessage`, and the widget accepts messages only from the Nova origin.

## Author
Ilya Borzyh

## Gemini usage accounting

Railway runs `python migrate.py` from /Backend before starting Nova. Existing databases must be at version 020.
Fresh imports of `Database/NovaDb.sql` already include the table. Migration 021 is independent.
No backfill is possible from message counts. Refresh the admin AI Usage screen after the first request.
Only the admin endpoint `GET /api/admin/ai-usage?days=30` (or `days=1`) exposes aggregate counts.
Each returned API call has a row, including tool rounds. Searches share the chat answer ID.
Anonymous website previews have no business ID. Deleting a business deletes its usage.
No prompt, customer details, URL or response text is saved in this table.

Use https://ai.google.dev/gemini-api/docs/pricing to update PRICES in Backend/services/ai_usage.py
when adding models or changing standard rates. USD estimates are frozen per call. Reports convert
at the available USD/ILS rate and include the current UTC date. Credits, tool fees and taxes are
excluded. Missing metadata, unknown model prices, failed requests without responses and lost writes
can make totals incomplete. Reconcile actual charges against the Google bill.

## Production migrations

Railway service Nova uses /Backend as its root, pre-deploy command `python migrate.py`,
health check `/`. The existing app database is selected by MYSQL_DATABASE.
Legacy migrations 001–020 in Database/migrations are manual only. For new installations
import Database/NovaDb.sql before starting the service. From 021 onward, add one
retry-safe SQL statement per numbered file in Backend/migrations and update the fresh schema.
Never edit applied files. The runner serializes deploys with GET_LOCK and tracks checksums
in schema_migrations. If a step fails, check the pre-deploy logs and the table state
before retrying. MySQL DDL may already have committed.
