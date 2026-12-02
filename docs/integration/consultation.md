# CV11 - WordPress Consultation Form Integration

## 1. Overview

WordPress consultation form -> C360 Source Record
-> C360 Customer -> CRM Lead.

The integration uses HMAC-SHA256, a dedicated integration
user and an idempotent source_record_id.

## 2. Components

- WordPress plugin:
  integrations/wordpress/c360-consultation/
- Frappe API:
  cellphones_c360.api.consultation.submit
- CRM fixtures:
  cellphones_c360/fixtures/

## 3. CRM Setup

Prerequisites:
- Frappe v15
- Frappe CRM
- cellphones_c360 installed

Run the site migration to import fixtures and apply the native Lead layouts and form script.

Create an enabled System User for website consultation.

Assign role:
C360 Website Form Integration

Configure site_config.json using bench set-config:

- c360_consultation_webhook_secret
- c360_consultation_integration_user

Use a dedicated strong secret.
Do not reuse the WooCommerce webhook secret.

Never commit passwords, secrets or site_config.json.

## 4. WordPress Setup

Copy c360-consultation into wp-content/plugins/
and activate it in WordPress.

Configure wp-config.php:

- C360_CONSULTATION_URL
- C360_CONSULTATION_SECRET

Both sides must use the same consultation secret.

Create a WordPress page with shortcode:

[c360_consultation_form]

## 5. Data Mapping

Consultation submissions capture:

- Customer name
- Phone number
- Email
- Interested product
- Consultation note
- Separate, optional marketing consent

A verified submission creates or links a C360 Customer and creates a CRM Lead with status **New** and source **Website**. If intake requests verification, **Resolve Identity** creates the Lead from the stored request after the reviewer selects the verified customer.

The Lead starts in the manager's queue. Managers use **Lead Owner** in the native **Consultation Information** panel to assign it. Sales Users follow their existing Lead visibility and Customer 360 access. The linked profile opens from the panel for users who can read that profile.

## 6. Duplicate Handling

A customer submitting multiple different consultations
can be linked to the same C360 Customer.

Separate consultations may create separate CRM Leads.

Replaying the same source_record_id returns replay
instead of creating another Lead.

For a previously resolved WordPress request, open the Linked C360 Source Record and choose **Process Consultation Lead**. The action returns the original Lead on repeated use and requires write access to both the source and verified customer.

## 7. Verified Staging Tests

- Consultation form submission: PASS
- Customer Intake creation: PASS
- CRM Lead creation: PASS
- Marketing consent unchecked (0): PASS
- Marketing consent checked (1): PASS
- Existing customer reuse: PASS
- Same-request replay: PASS
- Unsigned request rejected: PASS

These results were verified on the local staging
environment, not on a fresh installation.

## 8. Deployment Notes

Fixture exports contain Roles, Custom Fields and
Custom DocPerm records.

Integration users and secrets are environment-specific
and must be configured separately.

Do not merge into main before team review.
