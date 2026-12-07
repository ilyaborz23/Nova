# Nova for Business - technical guide

How Nova is built, how to run it, and its REST API. For what Nova does, see the [README](../README.md).

Full Stack Web Developer final project (John Bryce): a platform where any business creates its own AI assistant.
The assistant answers the business's customers on its website, takes facts from the business's own documents (RAG),
collects leads and books appointments. Powered by Google Gemini.

**GitHub:** https://github.com/ilyaborz23/Nova

## Features
**For the business owner (dashboard, login required)**
- Register: email, password and business name. Each owner has one business.
- Business settings: description, services and prices, working hours, greeting, tone of voice, time zone, chat address.
- Knowledge base: upload `.pdf`, `.txt`, `.md` files (price list, FAQ, policies). The bot answers from them.
- Bookings: the requests the bot took, with status *new / confirmed / cancelled*.
- Leads: customers who left a phone number to be called back.
- Conversations: read every chat between customers and the bot.
- Chat button and window look: assistant name, brand color, own icon/logo, chat language (English, Hebrew with RTL, Russian), with a live preview.
- "Add to your site": a one-line `<script>` that adds the chat button to any website, and a direct chat link.

**Two-factor login (required for Nova admins)**
- Business owners log in with email and password. A Nova admin is also asked for a 6-digit code
  from an authenticator app (Google / Microsoft Authenticator).
- First login: scan a QR code, type the first code, save 10 one-time recovery codes (shown once).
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
| `bookings` | Booking requests: service, `starts_at` (business local time), status |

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

Two customers cannot book the same time: the second one hears that the slot is taken.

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
| `JWT_SECRET` | Random secret, 32+ characters, signs the owners' login tokens: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `JWT_DAYS` | How long a login lasts (7 days) |
| `TOTP_ENCRYPTION_KEY` | Encrypts the two-factor secrets in the DB. Generate once: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Changing it breaks everyone's 2FA (reset them) |
| `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD` | MySQL connection |
| `MYSQL_DATABASE` | `NovaDB` |
| `FRONTEND_URL` | React app address allowed by CORS (default `http://localhost:5173`) |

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

## REST API
**Auth**
| Method | Route | Description |
|--------|-------|-------------|
| POST | `/api/auth/register` | `{ email, password, business_name }` → `{ token, business }` |
| POST | `/api/auth/login` | `{ email, password }` → `{ token, business }`; for an admin `{ mfa_token, mfa: "setup" \| "verify" }` |
| POST | `/api/auth/2fa/setup` | Admins (header: the `mfa_token`) → `{ secret, otpauth_uri, qr_svg }` to scan |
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

## Adding the chat to a website
```html
<script src="https://YOUR-NOVA-HOST/widget.js" data-business="your-slug" defer></script>
```
The script adds a round button in the business's color with its icon. A click opens the chat window above it in the
bottom corner (full screen on phones); the button turns into ✕. `data-position="left"` puts it on the left.
The chat is an iframe of the Nova app (`/chat/{slug}?embed=1`); it tells the button its color and icon and asks
it to close through `postMessage`, and the widget accepts messages only from the Nova origin.

## Author
Ilya Borzyh
