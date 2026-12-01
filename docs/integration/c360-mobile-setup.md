# CV11 - C360 Mobile Website Setup

## 1. Requirements

- WordPress
- WooCommerce
- Flatsome theme (licensed installation)
- PHP and MySQL compatible with WordPress
- cellphones_c360 / Frappe CRM for CRM integration

## 2. Catalog

File: data/seed/cv11_phone_catalog.csv

Contains 25 demo smartphone SKUs from six brands:
Apple, Samsung, Xiaomi, OPPO, vivo and realme.

Import products into WooCommerce using the CSV importer.
Check column mapping, SKU, price, stock and categories.

Prices and stock quantities are for academic demo use.

## 3. WordPress Plugins

Copy these folders into wp-content/plugins/:

- integrations/wordpress/c360-mobile-home
- integrations/wordpress/c360-consultation
- integrations/wordpress/c360-woocommerce

Activate them from WordPress Admin.

The C360 Mobile homepage plugin creates a demo storefront
and sets it as the WordPress homepage when activated.

## 4. CRM Integration

Configure WooCommerce order.created webhook and
the consultation API using the integration documentation:

- docs/integration/woocommerce.md
- docs/integration/consultation.md

Use environment-specific URLs and separate HMAC secrets.

On another computer, localhost refers to that computer.
Update integration URLs to point to its own CRM deployment.

## 5. Important Notes

- The original WordPress database is NOT included.
- Existing orders and customer information are NOT included.
- Flatsome must be installed separately.
- Product images may need to be added separately.
- WordPress pages, menus and theme settings may require setup.
- Integration users and secrets must be configured separately.
- The original 49 watch products were archived only on the
  local demo database; they are not included in the new catalog.

## 6. Verification

1. Confirm 25 smartphone products are visible.
2. Confirm the C360 Mobile homepage is displayed.
3. Submit a consultation form and verify CRM Lead creation.
4. Place a demo phone order and verify Customer Order sync.
5. Verify webhook authentication and idempotency.

The phone order end-to-end test must be completed after
deployment.

## 7. Import catalog nhanh bang PowerShell

Tren Windows, tai thu muc goc repository:

powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\scripts\cv11_import_catalog.ps1" -CsvPath ".\data\seed\cv11_phone_catalog.csv" -Apply

Script chi ket noi WordPress localhost.
Can WooCommerce REST API key co quyen Read/Write.
Khong commit Consumer Key hoac Consumer Secret.
