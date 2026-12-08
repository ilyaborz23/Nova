# WhatsApp notifications - setup

Nova tells business owners about new leads, booking requests and customers who ask for a person.
By WhatsApp this goes through the official **Meta WhatsApp Cloud API**. A business may start a WhatsApp
chat only with a **message template** approved by Meta, so Nova sends three templates, filled with the details.

Without `WHATSAPP_TOKEN` and `WHATSAPP_PHONE_NUMBER_ID` in `Backend/.env`, Nova just doesn't send WhatsApp messages
(email still works).

## 1. Test it (free, about 15 minutes)

1. Go to https://developers.facebook.com → **My Apps** → **Create app** → type **Business**, then add the **WhatsApp** product.
2. **WhatsApp → API Setup** gives you a free test number. Copy:
   - **Phone number ID** → `WHATSAPP_PHONE_NUMBER_ID`
   - **Temporary access token** → `WHATSAPP_TOKEN` (it lasts 24 hours; a permanent one is in step 3 below)
3. In **To**, add your own WhatsApp number and confirm it with the code (the test number may send to up to 5 numbers).
4. Restart the backend. In the dashboard, **Business settings → Notifications**: enter the same number
   (`+972 52 123 4567`), **Save**, **Send a test**. You should get Meta's "Hello World" message:
   the connection works.
5. Lead, booking and "person needed" messages start to arrive after the templates below are approved.

## 2. Templates to submit

**WhatsApp Manager → Message templates → Create template**, category **Utility**.
Create each template with the **exact name**, once per language you need
(`he` Hebrew, `en` English, `ru` Russian; the owner picks the language in Settings).
The `{{n}}` placeholders must stay in this order: Nova fills them in this order.
Meta asks for a sample value of each one when you submit.

### `nova_new_lead`
`{{1}}` business · `{{2}}` name · `{{3}}` phone · `{{4}}` request · `{{5}}` link to the conversation

- **en:** New lead from the {{1}} chat. Name: {{2}}. Phone: {{3}}. Request: {{4}}. Conversation: {{5}} Please call them back soon.
- **he:** ליד חדש מהצ'אט של {{1}}. שם: {{2}}. טלפון: {{3}}. בקשה: {{4}}. השיחה: {{5}} כדאי לחזור אליו בהקדם.
- **ru:** Новый лид из чата {{1}}. Имя: {{2}}. Телефон: {{3}}. Запрос: {{4}}. Переписка: {{5}} Перезвоните поскорее.

### `nova_new_booking`
`{{1}}` business · `{{2}}` service · `{{3}}` date and time · `{{4}}` name · `{{5}}` phone · `{{6}}` link

- **en:** New booking request from the {{1}} chat: {{2}} on {{3}}. Name: {{4}}. Phone: {{5}}. Conversation: {{6}} Confirm or cancel it in your Nova dashboard.
- **he:** בקשת תור חדשה מהצ'אט של {{1}}: {{2}} ב-{{3}}. שם: {{4}}. טלפון: {{5}}. השיחה: {{6}} אשרו או בטלו אותה בלוח הבקרה של Nova.
- **ru:** Новая заявка на запись из чата {{1}}: {{2}}, {{3}}. Имя: {{4}}. Телефон: {{5}}. Переписка: {{6}} Подтвердите или отмените её в кабинете Nova.

### `nova_human_needed`
`{{1}}` business · `{{2}}` reason · `{{3}}` minutes · `{{4}}` link

- **en:** A customer in the {{1}} chat asked to talk to a person. Reason: {{2}}. Reply within {{3}} minutes here: {{4}} After that the bot answers them again.
- **he:** לקוח בצ'אט של {{1}} ביקש לדבר עם נציג. סיבה: {{2}}. ענו תוך {{3}} דקות כאן: {{4}} אחרי זה הבוט יחזור לענות לו.
- **ru:** Клиент в чате {{1}} просит живого человека. Причина: {{2}}. Ответьте в течение {{3}} мин. здесь: {{4}} Потом бот снова начнёт отвечать сам.

## 3. For real customers

- **A permanent token:** Business settings → **System users** → add one → **Generate token** for your app
  with the `whatsapp_business_messaging` permission → `WHATSAPP_TOKEN`.
- **Your own sender number:** WhatsApp Manager → **Phone numbers** → add a number that is not used in the WhatsApp app.
- **Business verification** and a **payment method** in Meta Business settings. Meta charges per template
  message; prices per country: https://developers.facebook.com/docs/whatsapp/pricing
- `FRONTEND_URL` must be the real dashboard address (`https://...`), because it is the link in every message.

If a message is not sent, the backend log says why (for example "template name does not exist in the translation"
= the template is not approved yet in that language).
