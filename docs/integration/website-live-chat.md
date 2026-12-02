# Website Live Chat and Inbox

C360 Mobile uses its existing WordPress chat widget. WordPress signs server-to-server requests to the Frappe chat bridge. The bridge writes Website Live Chat to the same Social Account, Social Conversation and Social Message DocTypes used for Messenger. The native CRM route remains /crm/social-inbox and is displayed as Inbox.

## Install

1. Back up the WordPress and Frappe databases and local configuration.
2. Deploy the updated cellphones_c360 app. Run bench --site crm.localhost migrate from the Bench directory. The migration adds Website Live Chat to the Inbox schema and provisions the C360 Mobile Website account.
3. Apply the Inbox frontend patch in frappe-crm-native/patches/cellphones-c360.patch through the repository's native CRM setup. On an installation that already has the Messenger Inbox, apply the final Inbox patch in that series. Build from the native CRM frontend directory with yarn build and refresh the CRM page.
4. Copy integrations/wordpress/mu-plugins/c360-crm-chat.php into wp-content/mu-plugins/ over the backed-up copy. Enable one chat widget on this WordPress site. Keep Tawk.to embeds disabled on pages using this widget.

## Configure

- Set c360_chat_secret in the Frappe site's private site_config.json. Generate a dedicated random secret of at least 40 characters. The bridge uses the existing c360_consultation_integration_user unless c360_chat_integration_user names another enabled user with the C360 Website Form Integration role.
- Set C360_CHAT_SECRET in WordPress to the same secret. The sample integrations/wordpress/c360-config.example.php reads site configuration from the environment. Keep these values outside the WordPress public directory and Git.
- Set C360_CHAT_URL to the bridge endpoint. The Windows XAMPP and Docker setup uses http://127.0.0.1:8000/api/method/cellphones_c360.api.chat.bridge. The plugin sets Host to crm.localhost:8000 for this exact loopback route. For a separate deployment, use the endpoint's HTTPS URL.
- Verify that the C360 Mobile Website account is active under Social Account. The Inbox uses the existing Messenger account and credentials independently.

## Operate and verify

- Open **Inbox** in native CRM. Use **Website**, **Messenger** or **All Channels**, then filter by customer, status or assignee. Support agents can claim an unassigned conversation. Managers can assign an allowed employee.
- Website conversations start at **New**. Assigning or replying opens the conversation. **Resolved** closes staff replies until the conversation is opened again or the visitor sends another message.
- Customer Intake creates a profile for new contact details and links an exact match by the existing verification rules. A possible match goes to **Needs Review**. An authorized reviewer can confirm the identity from Inbox with a reason or use **Resolve Identity** on the Source Record. Afterwards, the conversation appears under the customer's **Inbox** tab.
- Agents create a Lead explicitly after the customer is linked and they have the existing Lead and Customer 360 permissions. Starting a chat does not create a Lead.
- Use two browser sessions with synthetic data to check the customer and staff experience. Send from WordPress, filter to Website in Inbox, reply and reload WordPress. A guest's 30-day HttpOnly cookie restores their conversation on the same browser. A signed-in WordPress customer uses an account-scoped session and billing contact defaults. Guest and signed-in histories are separate.
- Repeat the same request ID to verify one saved message. Try a separate guest profile to verify isolation. The visitor polls while the chat is visible, so an Inbox reply typically appears within one polling interval.

Tawk.to's public webhooks support chat start, end and transcript events. Its Workflows product also documents in-product replies. The repository's local setup uses the signed bridge for live replies, since the team Tawk.to configuration and an external reply path were unavailable for verification. Refer to [Tawk.to webhook events](https://developer.tawk.to/webhooks/) and [workflow actions](https://help.tawk.to/article/workflow-steps).

## Deployment verification

- On the running XAMPP and Frappe sites, a synthetic visitor sent a message in WordPress and a Customer Service agent replied from Inbox. The reply appeared on the website and remained after reload. See the [employee view](../../screenshots/cv11-live-chat-inbox.png) and [visitor view](../../screenshots/cv11-live-chat-website.png).
- Live checks covered an existing customer, a Needs Review match resolved by an authorized reviewer, session isolation, repeated sends, staff assignment and both Inbox channel filters. The Frappe test suite also verified manual Lead creation after identity was linked and the duplicate request returned the same Lead.
- The regression run passed 57 of 58 Frappe tests and 13 of 13 WooCommerce and Messenger integration tests. The existing Loyalty test `test_settings_and_reward_management_api` failed on the type of the `modified` field. The Messenger account accepted a real Meta profile request. A fresh Messenger send and reply with an opt-in external tester remains unverified.
