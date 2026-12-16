# WhatsApp and Instagram - setup

Customers write to the business in WhatsApp or Instagram and the same assistant answers there: the same knowledge,
leads, bookings and calendar. The chats appear in the owner's inbox, and the owner's answers go back to the app.

One Meta app serves the whole platform. Its keys go into the backend's variables (never into the repository):

| Variable | Where it is in Meta |
|---|---|
| `META_APP_SECRET` | App settings → Basic → App secret |
| `META_VERIFY_TOKEN` | your own long random string |
| `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET` | the Instagram use case → API setup with Instagram login |

Run `Database/migrations/018_channels.sql` once before deploying this version.

## Webhook

Callback URL, the same one for WhatsApp and Instagram: `https://<your API address>/api/channels/meta/webhook`,
Verify token: the value of `META_VERIFY_TOKEN`. Subscribe to the field **messages** in both products.

## WhatsApp

In Meta: WhatsApp → **Step 1. Try it out** gives a free test number. In Nova: Admin → a business → **WhatsApp**,
paste the Phone Number ID, the Messaging account ID and the token. The test number writes only to the
recipients added on Meta's page, and the token of that page is temporary. For a real number create a permanent token:
Business settings → System users → Generate token, with `whatsapp_business_messaging` and `whatsapp_business_management`.

## Instagram

Add the redirect address `https://<your API address>/api/integrations/instagram/callback` in the Instagram login
settings. The owner then presses Dashboard → Integrations → **Connect Instagram**. The account must be professional
(Business or Creator). Until App Review, only accounts added to the app as testers can connect.
Tokens live 60 days; Nova renews them by itself.

## Rules and limits

- Meta lets a business write only within 24 hours of the customer's last message. Later, the inbox shows an error.
- A customer who comes back after 24 quiet hours starts a new chat, which counts toward the plan's monthly chats.
- The assistant reads text only. A photo or a voice message gets a short "please write it in words".
- When the owner answers in the Instagram app itself, the assistant stays silent in that chat, as after a takeover.
- WhatsApp: since October 2026 a number has 1,000 free answers a month, then Meta charges for each one.

## Before selling it to clients

Business verification and App Review (`whatsapp_business_messaging`, `whatsapp_business_management`,
`instagram_business_basic`, `instagram_business_manage_messages`), and the privacy policy must mention Meta.
