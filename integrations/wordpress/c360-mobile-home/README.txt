C360 Mobile - Storefront Homepage (CV11)
======================================

INSTALLED SYSTEMS (NOT CHANGED):
- WordPress, Flatsome theme, WooCommerce
- 25 phone products and 49 draft/hidden watch products
- WooCommerce and Consultation integrations with Frappe CRM
- Existing posts, orders, and products are preserved

INSTALLATION
1. Back up shopdongho database (already done in the conversation).
2. WordPress Admin > Plugins > Add New > Upload Plugin.
3. Upload C360_Mobile_Homepage_WordPress.zip and Activate.
4. Activation creates the page "C360 Mobile - Điện thoại & Công nghệ" with shortcode
   [c360_mobile_home], switches the homepage to it and changes site title to C360 Mobile.
5. View http://localhost/shopdongho and refresh the page (Ctrl+F5).

NOTES
- Only the homepage changes automatically. Old homepage remains saved.
- Flatsome header logo may still show "FLATSOME". Update it manually in Flatsome
  Theme Options > Header > Logo & Site Identity; avoid editing the parent theme.
- Imported products currently have no pictures. Designed CSS phone placeholders
  are displayed until you add product images.
- Banner, prices and brand names are illustrative demo content.
- Change the consultation page link as needed if its slug is different.

ROLLBACK
- WordPress Admin > Plugins > Deactivate "C360 Mobile - Storefront Homepage".
- The previous WordPress homepage and site title are restored if unchanged by hand.
- The newly created page remains in Pages (for safe recovery), but stops rendering
  its shortcode while the plugin is inactive.
- WooCommerce products, orders, and CRM are never removed by this plugin.

FOR GITHUB
- Copy the c360-mobile-home folder to integrations/wordpress/c360-mobile-home.
- Do not commit wp-config.php, MySQL backup, API keys or .env.
