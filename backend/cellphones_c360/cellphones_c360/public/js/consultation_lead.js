class CRMLead {
  async onLoad() {
    if (!this.doc.custom_consultation_source) return

    const customer = await call(
      'cellphones_c360.api.consultation.get_consultation_customer',
      { lead: this.doc.name },
    )
    if (!customer?.name) return

    const escapedName = customer.name.replace(/[&<>"']/g, (character) => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;',
    })[character])
    const profile = '/crm/customer360/' + encodeURIComponent(customer.name)
    this.setFieldHtml(
      'custom_consultation_customer',
      '<a class="underline" href="' + profile + '">Hồ sơ Customer 360 · ' + escapedName + '</a>',
    )
  }
}
