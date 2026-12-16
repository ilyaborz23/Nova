# WhatsApp and Instagram - setup

Customers write to the business in WhatsApp or Instagram and the same assistant answers there: the same knowledge,
leads, bookings and calendar. The chats appear in the owner's inbox, and the owner's answers go back to the app.

One Meta app serves the whole platform. Its keys go into the backend's variables (never into the repository):

| Variable | Where it is in Meta |
|---|---|
| `META_APP_SECRET` | App settings → Basic → App secret |
| `META_VERIFY_TOKEN` | your own long random string |
| `META_APP_ID` | App settings → Basic → App ID |
| `META_INSTAGRAM_CONFIG_ID` | the Instagram use case → API setup with Unified login → the configuration's ID |

Run `Database/migrations/018_channels.sql` once before deploying this version.

## Webhook

Callback URL, the same one for WhatsApp and Instagram: `https://<your API address>/api/channels/meta/webhook`,
Verify token: the value of `META_VERIFY_TOKEN`. Subscribe to the field **messages** in both products.

## WhatsApp

In Meta: WhatsApp → **Step 1. Try it out** gives a free test number. In Nova: Admin → a business → **WhatsApp**,
paste the Phone Number ID, the Messaging account ID and the token. The test number writes only to the
recipients added on Meta's page, and the token of that page is temporary. For a real number create a permanent token:
Business settings → System users → Generate token, with `whatsapp_business_messaging` and `whatsapp_business_management`.

### Owners connect their own number (Embedded Signup)

With `META_APP_ID` (App settings → Basic → App ID) and `META_SIGNUP_CONFIG_ID` set, Dashboard → Integrations shows
**Connect WhatsApp**: Meta's window opens, the owner logs in and chooses the number, Nova does the rest. Set it up once:

1. **Facebook Login for Business → Settings → Client OAuth settings**: Client OAuth login, Web OAuth login, Enforce
   HTTPS, Embedded Browser OAuth login, Strict Mode and **Login with the JavaScript SDK** = Yes. Add
   `https://www.novachat.co.il/` to **Allowed domains** and to **Valid OAuth redirect URIs**.
2. **Facebook Login for Business → Configurations → Create configuration**: login variation *WhatsApp Embedded Signup*,
   permissions `whatsapp_business_management` and `whatsapp_business_messaging`. If it offers a token that never
   expires, take it: a 60-day one means owners must connect again (the page warns them 14 days before).
   The configuration's ID is `META_SIGNUP_CONFIG_ID`.
3. Webhook fields: **messages**, **account_update** and **smb_message_echoes** (the owner's answers from the
   WhatsApp Business app on the phone: the assistant then stays silent in that chat).
4. Before App Review only people with a role in the Meta app can use the window. Clients need Business
   verification and Advanced access to both permissions.

Each client pays Meta for their own number (WhatsApp Manager → Overview → Add payment method).

## Instagram

Meta apps made since October 2026 have only "API setup with **Unified login**" (the older "Instagram login" is closed to
them). The owner logs in with Instagram or Facebook; a Facebook Page is not needed, a business portfolio is.

1. The Instagram use case → **API setup with Unified login** → **Create new configuration** → Edit permissions: keep
   `instagram_basic` and `instagram_manage_messages` only. The token must never expire: Nova does not renew it.
   The configuration's ID is `META_INSTAGRAM_CONFIG_ID`.
2. **Register a new redirect URL**: `https://<your API address>/api/integrations/instagram/callback`.
3. **Configure webhooks** on the same page: the address and token above, the field **messages**.

The owner then presses Dashboard → Integrations → **Connect Instagram**. The account must be professional (Business or
Creator). Until App Review, only people with a role in the app can connect, and Meta sends webhooks only when
the app is Live. Meta's pages do not show the address for sending a message with this login: Nova uses
`graph.facebook.com/<account id>/messages`, not yet tried on a real account.

## Rules and limits

- Meta lets a business write only within 24 hours of the customer's last message. Later, the inbox shows an error.
- A customer who comes back after 24 quiet hours starts a new chat, which counts toward the plan's monthly chats.
- The assistant reads text only. A photo or a voice message gets a short "please write it in words".
- When the owner answers in the Instagram app itself, the assistant stays silent in that chat, as after a takeover.
- WhatsApp: since October 2026 a number has 1,000 free answers a month, then Meta charges for each one.

## Before selling it to clients

Business verification and App Review (`whatsapp_business_messaging`, `whatsapp_business_management`,
`instagram_basic`, `instagram_manage_messages`), and the privacy policy must mention Meta.
