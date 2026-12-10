# Paste into the CRM Lead automation's Execute Code action after verifying /doc.
# The webhook's Target Record is the administrator-selected archived Lead.
if not isinstance(payload, dict) or payload.get('event') != 'c360.consultation':
    raise UserError('C360: invalid event')

reference = payload.get('source_record_id', '')
if not isinstance(reference, str) or len(reference) != 39 or not reference.startswith('wp:'):
    raise UserError('C360: invalid reference')
for index in range(3, 39):
    allowed = '-' if index in (11, 16, 21, 26) else '0123456789abcdef'
    if reference[index] not in allowed:
        raise UserError('C360: invalid reference')

name = payload.get('customer_name', '')
phone = payload.get('phone_number', '')
email = payload.get('email', '')
product = payload.get('interested_product', '')
note = payload.get('consultation_note', '')
consent = payload.get('marketing_consent')
for value, minimum, maximum in ((name, 1, 140), (phone, 12, 13), (email, 0, 140),
                                (product, 1, 140), (note, 0, 2000)):
    if not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum:
        raise UserError('C360: invalid field')
if not phone.startswith('+84') or not phone[3:].isdigit() or not isinstance(consent, bool):
    raise UserError('C360: invalid contact details')
if not record or record.active or not record.source_id or not record.company_id or not record.user_id:
    raise UserError('C360: configure the archived Lead used by the webhook')

# Serialize requests before searching the reference. A concurrent update may
# result in a serialization failure. WordPress retries that request.
record.write({'x_studio_c360_webhook_guard': not record.x_studio_c360_webhook_guard})
leads = env['crm.lead'].with_context(active_test=False, mail_create_nosubscribe=True)
existing = leads.search([('x_studio_c360_website_ref', '=', reference)], limit=2)
if len(existing) > 1:
    raise UserError('C360: duplicate website reference')
if not existing:
    note_html = note.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    leads.create({
        'name': 'Tư vấn website · %s' % product,
        'type': 'lead',
        'contact_name': name,
        'phone': phone,
        'email_from': email or False,
        'description': note_html.replace('\n', '<br/>'),
        'source_id': record.source_id.id,
        'company_id': record.company_id.id,
        'team_id': record.team_id.id or False,
        'user_id': record.user_id.id,
        'x_studio_c360_website_ref': reference,
        'x_studio_c360_interested_product': product,
        'x_studio_c360_marketing_consent': consent,
    })
