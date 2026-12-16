# Meta App Review: что вставить и что записать

Начинать, когда Business Verification получит статус Verified.
Путь: Nova Chat → Use cases → WhatsApp → Customize → Become Tech Provider → 2. App Review.

## 1. Настройки приложения (App settings → Basic)

| Поле | Что указать |
|---|---|
| App icon | файл `nova-icon-1024.png` из этой папки |
| Privacy Policy URL | `https://www.novachat.co.il/privacy` |
| Terms of Service URL | `https://www.novachat.co.il/terms` |
| User data deletion (Data deletion instructions URL) | `https://www.novachat.co.il/privacy` |
| Category | Business / Messaging, что ближе из списка |
| App domains | `novachat.co.il` |

## 2. Тексты (вставлять на английском)

### whatsapp_business_messaging

> Nova (https://www.novachat.co.il) is an AI assistant platform for small businesses. A business connects its own WhatsApp
> Business number to Nova. When a customer writes to that number, Nova receives the message by webhook and sends an answer in
> the same chat: it answers questions about the business's services, prices and opening hours, and books appointments. The
> business owner sees every conversation in the Nova inbox and can reply to the customer from there; the assistant then stays
> silent. We use whatsapp_business_messaging to send these replies and to register the client's phone number. Nova
> replies only to customers who wrote to the business first, within the 24-hour customer service window. It does not send
> marketing messages.
>
> The video shows a business owner sending a message from the Nova inbox and the customer receiving it in WhatsApp.

### whatsapp_business_management

> Nova is a Tech Provider. Business owners connect their own WhatsApp Business account to Nova through Embedded Signup. We use
> whatsapp_business_management to access the WhatsApp Business account the client chose to share: to read its phone numbers,
> so that the client's chosen number is connected, and to subscribe our app to the account's webhooks, so that Nova receives
> the messages customers send to that number. Each client's access token is stored encrypted, is used only for that client's own
> account, and is deleted from Nova when the client disconnects WhatsApp in the dashboard.
>
> Nova does not have its own template editor. The video shows a message template being created in WhatsApp Manager.

## 3. Видео: два отдельных файла

Meta требует запись экрана (не скриншоты) и отдельное видео на каждое разрешение. Интерфейс Nova переключить на EN.
Запись в Windows: Win+Shift+S → значок видеокамеры, или Win+Alt+R. В кадре не должно быть ключей, паролей и чужих номеров.

Перед записью: временный ключ тестового номера мог закончиться. Если бот не отвечает, взять новый в
Meta (Step 1. Try it out) и вставить в Nova: Admin → Bella → WhatsApp.

### Видео 1: whatsapp_business_messaging

На экране рядом два окна: Nova (Conversations, кабинет Bella) и WhatsApp Web того телефона, который добавлен в получатели.

1. В WhatsApp Web написать тестовому номеру: `Hi, how much is a haircut?` Дождаться ответа бота.
2. В Nova открыть этот чат.
3. Внизу написать `Hello! This is Bella Hair Studio. How can I help you?` и нажать Send.
4. Показать, что это же сообщение пришло в WhatsApp Web. Подождать 2-3 секунды и остановить запись.

### Видео 2: whatsapp_business_management

1. Открыть WhatsApp Manager → Message templates → Create template.
2. Category: Utility, Name: `booking_reminder`, Language: English.
3. Body: `Hello, this is a reminder about your appointment tomorrow. Reply here if you need to change the time.`
4. Нажать Submit и показать, что шаблон появился в списке. Остановить запись.

## 4. Отправка

Begin App Review → у каждого разрешения вставить свой текст и своё видео → запросить Advanced access → Submit.
Черновики Meta не проверяет. Если появятся вопросы про обработку данных (Data handling), отвечать вместе с Claude:
ответы должны совпадать с тем, что делает Nova (серверы Railway в США, Google Gemini пишет ответы, Brevo шлёт письма).

После одобрения вернуть кнопку «Connect WhatsApp»: `META_SIGNUP_CONFIG_ID=3048572555502402` в Railway, сервис Nova.
