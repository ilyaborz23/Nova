# Nova Chat | Meta review materials

## Internal checklist before submitting

- Check the actual submission record and requested actions in Meta. Business verification and permission review are separate. Do not duplicate a pending request.
- Use dedicated test assets and a non-admin Nova owner account. Provide access instructions and test identifiers only in the private review form. Never include credentials, keys, real customers or unrelated inbox threads in recordings.
- Test the WhatsApp number and recipient before recording. If self-service signup is unavailable, describe the pre-connected test account. Only include onboarding instructions after testing the configuration with an app role.
- Record the two actions shown in the WhatsApp onboarding checklist. Show a customer initiating a chat, the Nova owner replying, and delivery on WhatsApp. For management, show a test template in WhatsApp Manager and the connected number in Nova. Label the two interfaces clearly. If the review form asks for template management within Nova, this is a gap. Nova has no template editor. Do not claim that it does.
- Instagram is a separate test. Confirm the exact permission names shown in the selected login configuration. Verify OAuth, account selection, webhook delivery, replies and disconnect with a professional test account before submission.
- Confirm the data handling answers with the owner, including Gemini processing, hosting, retention, subprocessors and deletion. Use only sections demonstrated by the submitted recordings.

## WhatsApp reviewer instructions (pre-connected demo)

Sign in at https://www.novachat.co.il/login using the review account supplied privately. Choose English. Open https://www.novachat.co.il/dashboard/integrations and identify the connected test number. From the authorized test WhatsApp recipient, send "What are your opening hours?" to that number. In https://www.novachat.co.il/dashboard/conversations open the new thread. Take over the conversation and reply "Thanks for contacting our team." Verify that the message arrives in the same WhatsApp chat.

### whatsapp_business_messaging

Nova helps a business answer customers who contact its WhatsApp number. Incoming messages arrive by webhook. The assistant uses the business knowledge base to answer service questions. A team member can take over in the inbox and send a reply to the customer. We use this permission to register eligible phone numbers and deliver replies in customer-initiated conversations.

### whatsapp_business_management

During Embedded Signup, Nova identifies the phone number selected by the owner and subscribes the app to events for the authorized WhatsApp Business Account. This allows Nova to route incoming messages to the correct business inbox. The owner manages message templates in Meta WhatsApp Manager. Nova does not create or edit templates.

## Instagram draft for use after live testing

### Professional account identification

Nova uses the authorized professional account ID and username to identify the account selected by the owner, display it in Integrations and associate incoming messages with the correct business.

### Message management

Nova receives customer-initiated direct messages via webhooks and sends replies on behalf of the connected professional account. The business can respond from the Nova inbox and take over from the automated assistant. Nova uses the conversation to answer business questions and handle customer requests.

### Test sequence and recording

Sign in with the dedicated Nova owner account, open Integrations, choose Connect Instagram and authorize the test professional account. Show the connected username. From a separate test profile send "Are you open on Friday?" to that account. Open the corresponding Nova conversation, take over, send a manual reply and show delivery in Instagram. Demonstrate disconnection last and restore the test setup before review.