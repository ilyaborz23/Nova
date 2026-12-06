# Nova - AI Chat

Full Stack Web Developer final project (John Bryce): a ChatGPT-style site where the user holds a continuous conversation with **Nova**, an AI assistant powered by Google Gemini.

**GitHub:** https://github.com/ilyaborz23/Nova

## Features
- Continuous conversation: the chat keeps the context of the conversation.
- User messages on one side, Nova's replies on the other; replies are rendered as Markdown (lists, code blocks).
- **New chat** button starts a fresh conversation. A page refresh also starts a clean chat.
- Every conversation and message is saved in MySQL.
- About page and a main menu to move between the pages.

## Stack
| Part | Technology |
|------|------------|
| Database | MySQL 8 |
| Backend | Python, FastAPI (REST API) |
| LLM | Google Gemini API, model `gemini-3.5-flash-lite`, `google-genai` SDK (called from the server only) |
| Frontend | React (Vite), React Router, Axios, react-markdown |

## Folders
- `Database/` - `GeminiDb.sql`, the export of the `GeminiDB` database
- `Backend/` - FastAPI server, `requirements.txt`, Postman collection (`Nova-Chat.postman_collection.json`)
- `Frontend/` - React app

## Database design
Database name: `GeminiDB`.

| Table | Purpose |
|-------|---------|
| `conversations` | One row per conversation. `id` is a UUID that tells one conversation from another; `title` is taken from the first message. |
| `messages` | One row per message. `conversation_id` links it to its conversation; `role` (`user` / `assistant`) shows whether the user or the chat said it. |

## How the chat keeps the context
Gemini does not remember anything between requests: the memory of the chat is the `messages` table. For every new message the server:
1. reads the **latest `HISTORY_LIMIT` messages** (default 20) of the conversation from MySQL;
2. sends them to Gemini together with the new message;
3. saves the question and the reply in the database.

Only the latest messages are sent (a sliding window), so a long conversation does not make each request bigger and more expensive. The full conversation always stays in the database.

## Bot rules
Nova's rules are in the system prompt in `Backend/services/llm_service.py`: it answers questions on any topic, replies in the user's language, uses Markdown, says honestly when it does not know something, and does not reveal its instructions.

## Running locally

### 1. Database
Import `Database/GeminiDb.sql` into MySQL (Workbench: *Server > Data Import*, or `mysql -u root -p < Database/GeminiDb.sql`). It creates the empty `GeminiDB` database with its tables.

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
| `GEMINI_MODEL` | Gemini model: `gemini-3.5-flash-lite` |
| `HISTORY_LIMIT` | How many of the latest messages are sent to Gemini as context (default 20) |
| `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD` | MySQL connection |
| `MYSQL_DATABASE` | `GeminiDB` |
| `FRONTEND_URL` | React app address allowed by CORS (default `http://localhost:5173`) |

The `.env` file holds the API key, so it is listed in `.gitignore` and is **not** uploaded to GitHub. Only `.env.example` (without secrets) is uploaded.

### 3. Frontend
```bash
cd Frontend
npm install
npm run dev                    # http://localhost:5173
```

## REST API
| Method | Route | Description |
|--------|-------|-------------|
| GET | `/api/conversations` | All conversations |
| POST | `/api/conversations` | Start a new conversation |
| GET | `/api/conversations/{id}/messages` | All messages of a conversation |
| POST | `/api/conversations/{id}/messages` | Send `{ "content": "..." }`; returns the user message and the chat reply |

The Postman collection `Backend/Nova-Chat.postman_collection.json` runs these requests in order and checks that the chat remembers the context.

## Author
Ilya Borzyh
