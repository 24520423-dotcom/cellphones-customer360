<?php
// CLI test using the installed WordPress and WooCommerce with a connection-local temporary table.
if ( 'cli' !== PHP_SAPI || empty( $argv[1] ) ) {
    exit( "Usage: php tests/test_odoo_wordpress.php <WordPress root>\n" );
}

function c360_test_assert( $ok, $name ) {
    if ( ! $ok ) {
        fwrite( STDERR, "FAIL $name\n" );
        exit( 1 );
    }
    echo "PASS $name\n";
}

define( 'C360_ODOO_URL', 'https://odoo.example.test' );
define( 'C360_ODOO_WEBHOOK_URL', 'https://odoo.example.test/web/hook/11111111-2222-4333-8444-555555555555' );
define( 'C360_ODOO_CONSULTATION_ENABLED', true );
define( 'C360_ODOO_API_KEY', 'fixture-bearer' );
define( 'C360_ODOO_DATABASE', 'fixture-db' );
define( 'C360_ODOO_COMPANY_ID', 1 );
define( 'C360_ODOO_PRICELIST_ID', 23 );
define( 'C360_ODOO_STORE_ID', 'fixture' );
define( 'C360_ODOO_SHIPPING_SKU', 'WC-SHIPPING' );
define( 'C360_ODOO_FEE_SKU', 'WC-FEE' );
define( 'C360_ODOO_TAX_MAP', array( 19 => 51 ) );
$_SERVER['HTTP_HOST'] = 'localhost:8080';
$_SERVER['REQUEST_URI'] = '/shopdongho/';
$GLOBALS['wp_filter']['option_active_plugins'][10][] = array(
    'function' => static function ( $plugins ) {
        return array_values( array_diff( $plugins, array( 'c360-odoo/c360-odoo.php' ) ) );
    },
    'accepted_args' => 1,
);
require rtrim( $argv[1], '/\\' ) . '/wp-load.php';
require_once __DIR__ . '/../integrations/wordpress/c360-odoo/c360-odoo.php';

global $wpdb;
$table = c360_odoo_queue_table();
$temporary_table = 'c360_test_' . bin2hex( random_bytes( 6 ) );
add_filter( 'query', static function ( $sql ) use ( $table, $temporary_table ) {
    if ( ! str_contains( $sql, $table ) ) {
        return $sql;
    }
    $sql = str_replace( $table, $temporary_table, $sql );
    return preg_replace( '/^CREATE TABLE/', 'CREATE TEMPORARY TABLE', $sql );
} );
add_filter( 'pre_schedule_event', '__return_true' );
c360_odoo_install_queue();

c360_odoo_register_consultation();
c360_test_assert( has_action( 'admin_post_nopriv_c360_submit_consultation', 'c360_odoo_submit_consultation' ) !== false, 'guest form handler' );
$demo_skus = array( 'C360-APL-IP15-128-BK', 'C360-SSG-S24-256-YL' );
list( $product, $second_product ) = array_map( static function ( $sku ) {
    $id = wc_get_product_id_by_sku( $sku );
    return $id ? wc_get_product( $id ) : false;
}, $demo_skus );
c360_test_assert( $product && $demo_skus[0] === $product->get_sku( 'edit' )
    && $second_product && $demo_skus[1] === $second_product->get_sku( 'edit' ), 'XAMPP products match both reconciled Linh demo SKUs' );
$form = do_shortcode( '[c360_consultation_form product_id="' . $product->get_id() . '"]' );
c360_test_assert( str_contains( $form, 'c360_consultation_nonce' ) && str_contains( $form, 'c360_website' )
    && str_contains( $form, esc_attr( $product->get_name() ) ), 'existing shortcode, nonce, honeypot, product prefill' );

$input = array(
    'source_record_id' => 'wp:11111111-2222-4333-8444-555555555555',
    'customer_name' => 'Khách kiểm thử',
    'phone_number' => '(090) 123-4567',
    'email' => 'Demo@Example.test',
    'interested_product' => 'Điện thoại kiểm thử',
    'consultation_note' => 'Tư vấn thêm',
    'marketing_consent' => '1',
);
$payload = c360_odoo_consultation_input( $input );
c360_test_assert( $payload['phone_number'] === '+84901234567' && $payload['email'] === 'demo@example.test'
    && $payload['marketing_consent'] && $payload['consultation_note'] === $input['consultation_note'], 'consultation mapping' );
c360_test_assert( null === c360_odoo_consultation_input( array_replace( $input, array( 'phone_number' => '123' ) ) )
    && null === c360_odoo_consultation_input( array_replace( $input, array( 'email' => 'bad-address' ) ) ), 'invalid phone and email' );

$calls = 0;
$webhook_mock = static function ( $pre, $args, $url ) use ( &$calls, $payload ) {
    if ( $url !== C360_ODOO_WEBHOOK_URL ) {
        return new WP_Error( 'unexpected_url' );
    }
    ++$calls;
    c360_test_assert( $args['sslverify'] && 0 === $args['redirection'] && json_decode( $args['body'], true ) === $payload, 'webhook payload and HTTPS transport options' );
    return 1 === $calls ? new WP_Error( 'http_request_failed', 'test' )
        : array( 'response' => array( 'code' => 200 ), 'body' => '{"status":"ok"}' );
};
add_filter( 'pre_http_request', $webhook_mock, 10, 3 );
$reference = $payload['source_record_id'];
c360_test_assert( c360_odoo_enqueue( 'consultation', $reference, 0, $payload )
    && c360_odoo_enqueue( 'consultation', $reference, 0, array_replace( $payload, array( 'customer_name' => 'Duplicate' ) ) )
    && 1 === (int) $wpdb->get_var( "SELECT COUNT(*) FROM $table" ), 'a repeated reference keeps one original payload' );
c360_odoo_process_queue();
$job = $wpdb->get_row( "SELECT * FROM $table" );
c360_test_assert( 'retry' === $job->status && 'transport:consultation' === $job->last_code && ! empty( $job->payload ), 'network failure persists the request for retry' );
$wpdb->update( $table, array( 'next_at' => '2000-01-01 00:00:00' ), array( 'id' => $job->id ) );
c360_odoo_process_queue();
$job = $wpdb->get_row( "SELECT * FROM $table" );
c360_test_assert( 'synced' === $job->status && '' === $job->payload && 2 === (int) $job->attempts, 'successful retry clears the consultation payload' );
c360_odoo_enqueue( 'consultation', $reference, 0, $payload );
c360_odoo_process_queue();
c360_test_assert( 2 === $calls, 'replayed acknowledgement is not sent again' );
remove_filter( 'pre_http_request', $webhook_mock, 10 );

// Observe the real WordPress handler through its redirect and wp_die hooks.
wp_using_ext_object_cache( true );
add_filter( 'wp_redirect', static function ( $location ) {
    $query = wp_parse_url( $location, PHP_URL_QUERY );
    parse_str( $query ?: '', $params );
    throw new RuntimeException( $params['c360_form'] ?? 'unexpected_redirect' );
} );
add_filter( 'wp_die_handler', static function () {
    return static function ( $message, $title, $args ) {
        throw new RuntimeException( (string) $args['response'] );
    };
} );
$submit = static function ( $form ) {
    $_POST = $form;
    try {
        c360_odoo_submit_consultation();
    } catch ( RuntimeException $result ) {
        return $result->getMessage();
    }
    return '';
};
$new_ref = 'wp:aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee';
$input['source_record_id'] = $new_ref;
c360_test_assert( '403' === $submit( $input ), 'missing form nonce returns HTTP 403' );
$input['c360_consultation_nonce'] = wp_create_nonce( 'c360_consultation_submit' );
$_SERVER['REMOTE_ADDR'] = '192.0.2.253';
c360_test_assert( 'success' === $submit( $input + array( 'c360_website' => 'filled' ) )
    && 1 === (int) $wpdb->get_var( "SELECT COUNT(*) FROM $table" ), 'honeypot suppresses the request' );
c360_test_assert( 'success' === $submit( $input )
    && 'pending' === $wpdb->get_var( $wpdb->prepare( "SELECT status FROM $table WHERE reference = %s", $new_ref ) ),
    'real form handler saves a valid submission in the temporary queue' );
for ( $i = 1; $i < 10; ++$i ) {
    if ( 'success' !== $submit( $input ) ) {
        c360_test_assert( false, 'first ten submissions per IP are accepted by the limiter' );
    }
}
c360_test_assert( 'limit' === $submit( $input ), 'the eleventh submission for the same IP is rate limited' );

function c360_test_sync_error( $callback, $reason, $retry ) {
    try {
        $callback();
    } catch ( C360_Odoo_Sync_Error $e ) {
        return $e->reason === $reason && $e->retry === $retry;
    }
    return false;
}

// The schema cache stays in PHP memory. All HTTP calls below are intercepted.
$order = new WC_Order();
$order->set_currency( 'VND' );
$order->set_billing_first_name( 'Khách' );
$order->set_billing_last_name( 'Kiểm thử' );
$order->set_billing_email( 'GUEST@EXAMPLE.TEST' );
$order->set_billing_phone( '(090) 123-4567' );
$order->set_payment_method( 'cod' );
$order->set_payment_method_title( 'Trả tiền mặt khi nhận hàng' );
$order->set_total( 316000 );
$order->set_discount_total( 30000 );
$order->set_date_paid( '2026-12-10 04:30:00' ); // WooCommerce may set it for processing COD.
$order->set_status( 'processing' );
$line = new WC_Order_Item_Product();
$line->set_product( $product );
$line->set_quantity( 2 );
$line->set_subtotal( 210000 );
$line->set_total( 180000 );
$line->set_taxes( array( 'total' => array( 19 => 18000 ), 'subtotal' => array( 19 => 21000 ) ) );
$order->add_item( $line );
$second_line = new WC_Order_Item_Product();
$second_line->set_product( $second_product );
$second_line->set_quantity( 1 );
$second_line->set_subtotal( 100000 );
$second_line->set_total( 100000 );
$order->add_item( $second_line );
$shipping = new WC_Order_Item_Shipping();
$shipping->set_method_title( 'Phí vận chuyển' );
$shipping->set_total( 20000 );
$order->add_item( $shipping );
$fee = new WC_Order_Item_Fee();
$fee->set_name( 'Điều chỉnh phí' );
$fee->set_total( -2000 );
$order->add_item( $fee );
$order->set_meta_data( array() );
$order->set_id( 900001 );
add_filter( 'woocommerce_order_number', static function ( $number, $woo_order ) {
    return 900001 === $woo_order->get_id() ? 'DEMO-41' : $number;
}, 10, 2 );

$order_calls = array();
$remote_order = array();
$mode = 'no_sku';
$respond = static function ( $result, $status = 200 ) {
    return array( 'response' => array( 'code' => $status ), 'body' => wp_json_encode( $result ) );
};
add_filter( 'pre_http_request', static function ( $pre, $args, $url ) use ( &$order_calls, &$remote_order, &$mode, $respond, $product, $second_product, $order ) {
    if ( ! str_starts_with( $url, C360_ODOO_URL . '/json/2/' ) ) {
        return new WP_Error( 'non_fixture_http_blocked' );
    }
    $operation = substr( $url, strlen( C360_ODOO_URL . '/json/2/' ) );
    $order_calls[] = $operation;
    $body = json_decode( $args['body'], true );
    if ( 'bearer fixture-bearer' !== ( $args['headers']['Authorization'] ?? '' ) || 'fixture-db' !== ( $args['headers']['X-Odoo-Database'] ?? '' )
        || array( 1 ) !== $body['context']['allowed_company_ids'] || ! $args['sslverify'] || $args['redirection'] ) {
        return new WP_Error( 'invalid_json2_transport' );
    }
    if ( 'unauthorized' === $mode ) {
        return $respond( array( 'name' => 'werkzeug.exceptions.Unauthorized' ), 401 );
    }
    if ( str_ends_with( $operation, '/has_access' ) ) {
        return $respond( ! ( 'no_create_access' === $mode && 'sale.order/has_access' === $operation && 'create' === $body['operation'] ) );
    }
    if ( str_ends_with( $operation, '/fields_get' ) ) {
        $known = array(
            'sale.order/fields_get' => array(
                'order_line' => array( 'type' => 'one2many', 'relation' => 'sale.order.line' ),
                'partner_id' => array( 'type' => 'many2one', 'relation' => 'res.partner' ),
                'x_studio_khoa_ong_bo_on_hang' => array( 'type' => 'char' ),
                'x_studio_tong_woocommerce' => array( 'type' => 'float' ),
                'x_studio_giam_gia_woocommerce' => array( 'type' => 'float' ),
                'x_studio_dau_vet_oi_chieu_on' => array( 'type' => 'char' ),
                'x_studio_ma_cong_thanh_toan' => array( 'type' => 'char' ),
                'x_studio_ten_cong_thanh_toan' => array( 'type' => 'char' ),
                'x_studio_woocommerce_a_ghi_nhan_thu_tien' => array( 'type' => 'boolean' ),
                'x_studio_thoi_iem_woocommerce_ghi_nhan_thu_tien' => array( 'type' => 'datetime' ),
                'x_studio_trang_thai_woocommerce' => array( 'type' => 'char' ),
            ),
            'sale.order.line/fields_get' => array(
                'product_id' => array( 'type' => 'many2one', 'relation' => 'product.product' ),
                'tax_ids' => array( 'type' => 'many2many', 'relation' => 'account.tax' ),
            ),
        );
        $requested = array_fill_keys( $body['allfields'], array( 'type' => 'char' ) );
        $standard = array_filter( $requested, static function ( $field ) {
            return ! str_starts_with( $field, 'x_' );
        }, ARRAY_FILTER_USE_KEY );
        $schema = array_intersect_key( $known[ $operation ] ?? array(), $requested ) + $standard;
        if ( 'wrong_schema' === $mode && 'sale.order/fields_get' === $operation ) {
            $schema['x_studio_woocommerce_a_ghi_nhan_thu_tien']['type'] = 'char';
        }
        if ( 'missing_order_key' === $mode && 'sale.order/fields_get' === $operation ) {
            unset( $schema['x_studio_khoa_ong_bo_on_hang'] );
        }
        return $respond( $schema );
    }
    switch ( $operation ) {
        case 'product.pricelist/search_read':
            return $respond( array( array( 'active' => true, 'currency_id' => array( 8, 'VND' ), 'company_id' => false ) ) );
        case 'res.currency/search_read':
            return $respond( array( array( 'id' => 8, 'name' => 'VND', 'rounding' => 1 ) ) );
        case 'sale.order/search_read':
            $reference = 'woocommerce:fixture:' . $order->get_id();
            if ( $body['domain'] !== array(
                '|', '|', array( 'x_studio_khoa_ong_bo_on_hang', '=', $reference ),
                array( 'client_order_ref', '=', $reference ),
                '&', array( 'client_order_ref', '=', 'WC-' . $order->get_order_number() ),
                array( 'x_studio_khoa_ong_bo_on_hang', '=', false ),
            ) ) {
                return new WP_Error( 'unexpected_order_lookup' );
            }
            return $respond( $remote_order ? array( $remote_order ) : array() );
        case 'product.product/search_read':
            if ( 'no_sku' === $mode ) {
                return $respond( array() );
            }
            return $respond( array(
                array( 'id' => 31, 'default_code' => 'wrong_sku_case' === $mode ? strtolower( $product->get_sku( 'edit' ) ) : $product->get_sku( 'edit' ), 'company_id' => false, 'type' => 'consu' ),
                array( 'id' => 32, 'default_code' => 'WC-SHIPPING', 'company_id' => false, 'type' => 'service' ),
                array( 'id' => 33, 'default_code' => 'WC-FEE', 'company_id' => false, 'type' => 'service' ),
                array( 'id' => 34, 'default_code' => $second_product->get_sku( 'edit' ), 'company_id' => false, 'type' => 'consu' ),
            ) );
        case 'res.partner/search_read':
            if ( array( array( 'email', 'ilike', 'guest@example.test' ) ) !== $body['domain']
                || false !== $body['context']['active_test'] ) {
                return new WP_Error( 'unexpected_partner_lookup' );
            }
            $near_match = array( 'id' => 76, 'email' => 'another-guest@example.test', 'active' => true );
            if ( 'new_partner' === $mode ) {
                return $respond( array( $near_match ) );
            }
            $row = array( 'id' => 77, 'email' => ' GUEST@example.test ', 'phone' => '+84 (98) 765 4321', 'active' => 'archived_partner' !== $mode );
            return $respond( 'duplicate_partner' === $mode ? array( $row, array( 'id' => 79 ) + $row ) : array( $row, $near_match ) );
        case 'res.partner/create':
            c360_test_assert( $body['vals_list'][0]['phone'] === '+84901234567'
                && $body['vals_list'][0]['email'] === 'guest@example.test', 'new partner normalized before JSON-2 create' );
            return $respond( array( 78 ) );
        case 'sale.order/create':
            $remote_order = $body['vals_list'][0];
            $commands = $remote_order['order_line'];
            $untaxed = 900004 === $order->get_id();
            $expected_tax = array( array( 6, 0, $untaxed ? array() : array( 51 ) ) );
            c360_test_assert( $remote_order['partner_id'] === ( 'new_partner' === $mode ? 78 : 77 )
                && $remote_order['client_order_ref'] === ( 900001 === $order->get_id() ? 'WC-DEMO-41' : 'WC-' . $order->get_id() )
                && $remote_order['x_studio_khoa_ong_bo_on_hang'] === 'woocommerce:fixture:' . $order->get_id()
                && false === $remote_order['x_studio_woocommerce_a_ghi_nhan_thu_tien']
                && false === $remote_order['x_studio_thoi_iem_woocommerce_ghi_nhan_thu_tien']
                && $remote_order['x_studio_giam_gia_woocommerce'] == 30000
                && $remote_order['x_studio_tong_woocommerce'] == ( $untaxed ? 298000 : 316000 )
                && 1 === preg_match( '/^[a-f0-9]{64}$/D', $remote_order['x_studio_dau_vet_oi_chieu_on'] )
                && 'cod' === $remote_order['x_studio_ma_cong_thanh_toan']
                && 'Trả tiền mặt khi nhận hàng' === $remote_order['x_studio_ten_cong_thanh_toan']
                && 'processing' === $remote_order['x_studio_trang_thai_woocommerce']
                && $commands[0][2]['product_id'] === 31 && $commands[0][2]['product_uom_qty'] == 2
                && $commands[0][2]['price_unit'] == 105000
                && abs( $commands[0][2]['discount'] - 100 / 7 ) < 0.000001
                && $commands[0][2]['tax_ids'] === $expected_tax
                && $commands[1][2]['tax_ids'] === array( array( 6, 0, array() ) )
                && $commands[1][2]['product_id'] === 34 && $commands[1][2]['price_unit'] == 100000
                && $commands[2][2]['product_id'] === 32 && $commands[2][2]['price_unit'] == 20000
                && $commands[3][2]['product_id'] === 33 && $commands[3][2]['price_unit'] == -2000,
                'JSON-2 quotation uses WC public number, stable order key, two distinct products and unpaid COD' );
            $remote_order = array( 'id' => 900, 'state' => 'draft', 'company_id' => array( 1, 'Company' ), 'currency_id' => array( 8, 'VND' ), 'amount_total' => $untaxed ? 298000 : 316000 ) + $remote_order;
            return 'lost_ack' === $mode ? new WP_Error( 'http_request_failed', 'test after commit' ) : $respond( array( 900 ) );
        case 'sale.order.line/search_read':
            $first = array( 'product_id' => array( 31, 'First product' ), 'product_uom_qty' => 2, 'price_subtotal' => 180000, 'price_total' => 900004 === $order->get_id() ? 180000 : 198000 );
            if ( 'bad_reconciliation' === $mode ) {
                $first['price_subtotal'] = 180001;
            }
            if ( 'wrong_line_product' === $mode ) {
                $first['product_id'] = array( 34, 'Second product' );
            }
            return $respond( array(
                $first,
                array( 'product_id' => array( 34, 'Second product' ), 'product_uom_qty' => 1, 'price_subtotal' => 100000, 'price_total' => 100000 ),
                array( 'product_id' => array( 32, 'Shipping' ), 'product_uom_qty' => 1, 'price_subtotal' => 20000, 'price_total' => 20000 ),
                array( 'product_id' => array( 33, 'Fee' ), 'product_uom_qty' => 1, 'price_subtotal' => -2000, 'price_total' => -2000 ),
            ) );
        case 'sale.order/write':
            $remote_order = array_replace( $remote_order, $body['vals'] );
            return $respond( true );
    }
    return new WP_Error( 'unmocked_json2_call' );
}, 10, 3 );

$ref = c360_odoo_order_reference( $order->get_id() );
c360_odoo_enqueue_order( $order );
$job = $wpdb->get_row( $wpdb->prepare( "SELECT * FROM $table WHERE reference = %s", $ref ) );
$export = static function () use ( $order, $job ) {
    return c360_odoo_export_order( $order, $job );
};
$mode = 'no_create_access';
c360_test_assert( c360_test_sync_error( static function () {
    ( new C360_Odoo_API() )->verify_order_access();
}, 'missing_model_access:sale.order/create', false ), 'read-only permission check detects missing create access before cutover' );
$mode = 'ok';
( new C360_Odoo_API() )->verify_order_access();
c360_test_assert( ! in_array( 'sale.order/create', $order_calls, true ), 'permission check sends no create request' );
$mode = 'missing_order_key';
c360_test_assert( c360_test_sync_error( $export, 'missing_field:sale.order.x_studio_khoa_ong_bo_on_hang', false ), 'Studio technical key is required before order export' );
$mode = 'wrong_schema';
c360_test_assert( c360_test_sync_error( $export, 'wrong_field_type:sale.order.x_studio_woocommerce_a_ghi_nhan_thu_tien', false )
    && ! in_array( 'sale.order/create', $order_calls, true ), 'wrong Studio field type is rejected before export' );
$mode = 'no_sku';
c360_test_assert( c360_test_sync_error( $export, 'missing_odoo_sku:' . $line->get_id(), false )
    && ! in_array( 'res.partner/search_read', $order_calls, true ), 'SKU mismatch stops before partner or order writes' );
$mode = 'wrong_sku_case';
c360_test_assert( c360_test_sync_error( $export, 'missing_odoo_sku:' . $line->get_id(), false ), 'SKU comparison is exact, including case' );
$mode = 'archived_partner';
c360_test_assert( c360_test_sync_error( $export, 'archived_partner_email', false )
    && ! in_array( 'res.partner/create', $order_calls, true ), 'archived contact with the same email prevents duplicate creation' );
$mode = 'duplicate_partner';
c360_test_assert( c360_test_sync_error( $export, 'multiple_partner_matches', false )
    && ! in_array( 'res.partner/create', $order_calls, true ), 'ambiguous partner identity stops for review' );
$mode = 'ok';
$order->set_billing_email( '' );
c360_test_assert( c360_test_sync_error( $export, 'invalid_billing_email', false ), 'an order needs a valid billing email even with a phone' );
$order->set_billing_email( 'GUEST@EXAMPLE.TEST' );
$mode = 'unauthorized';
c360_test_assert( c360_test_sync_error( $export, 'http_401:product.pricelist/search_read', false ), 'JSON-2 rejects bad authentication without automatic retry' );
$mode = 'lost_ack';
c360_test_assert( c360_test_sync_error( $export, 'transport:sale.order/create', true ), 'lost response after remote order creation is retryable' );
$mode = 'wrong_line_product';
c360_test_assert( c360_test_sync_error( $export, 'reconciliation_line_product:' . $line->get_id(), false )
    && ! in_array( 'sale.order/write', $order_calls, true ), 'a recovered draft with the wrong product fails reconciliation even when its amounts match' );
$mode = 'ok';
c360_test_assert( 900 === $export() && 900 === $export()
    && 1 === count( array_keys( $order_calls, 'sale.order/create', true ) )
    && ! in_array( 'res.partner/create', $order_calls, true ), 'repeat finds one quotation and reuses existing partner' );
$mode = 'bad_reconciliation';
c360_test_assert( c360_test_sync_error( $export, 'reconciliation_line_amount:' . $line->get_id(), false ), 'unexpected remote line total stops reconciliation' );
$mode = 'ok';
$order->update_meta_data( '_c360_payment_confirmed_at', '2026-12-10T05:10:00+00:00' );
c360_test_assert( 900 === $export() && true === $remote_order['x_studio_woocommerce_a_ghi_nhan_thu_tien']
    && '2026-12-10 05:10:00' === $remote_order['x_studio_thoi_iem_woocommerce_ghi_nhan_thu_tien']
    && 'draft' === $remote_order['state'], 'explicit COD collection updates metadata on the same draft quotation' );

unset( $remote_order['x_studio_khoa_ong_bo_on_hang'] );
c360_test_assert( c360_test_sync_error( $export, 'odoo_order_reference_requires_review', false ), 'an unlinked WC reference is left for manual review' );
$remote_order['client_order_ref'] = $ref;
c360_test_assert( 900 === $export() && $remote_order['client_order_ref'] === $ref
    && 1 === count( array_keys( $order_calls, 'sale.order/create', true ) ), 'a legacy order is reused without rewriting its historical reference' );

$remote_order = array();
$mode = 'ok';
$order->delete_meta_data( '_c360_payment_confirmed_at' );
$order->set_id( 900003 );
c360_odoo_enqueue_order( $order );
$job = $wpdb->get_row( $wpdb->prepare( "SELECT * FROM $table WHERE reference = %s", c360_odoo_order_reference( $order->get_id() ) ) );
c360_test_assert( 900 === c360_odoo_export_order( $order, $job ) && 77 === $remote_order['partner_id']
    && ! in_array( 'res.partner/create', $order_calls, true ), 'a separate order with the same normalized email reuses the Contact even if its phone differs' );

$remote_order = array();
$mode = 'new_partner';
$order->delete_meta_data( '_c360_payment_confirmed_at' );
$order->set_id( 900002 );
c360_odoo_enqueue_order( $order );
$job = $wpdb->get_row( $wpdb->prepare( "SELECT * FROM $table WHERE reference = %s", c360_odoo_order_reference( $order->get_id() ) ) );
c360_test_assert( 900 === c360_odoo_export_order( $order, $job ) && 78 === $remote_order['partner_id'], 'new order creates one normalized Contact and a draft quotation' );

$remote_order = array();
$mode = 'ok';
$order->set_id( 900004 );
$line->set_taxes( array( 'total' => array(), 'subtotal' => array() ) );
$order->set_total( 298000 );
c360_odoo_enqueue_order( $order );
$job = $wpdb->get_row( $wpdb->prepare( "SELECT * FROM $table WHERE reference = %s", c360_odoo_order_reference( $order->get_id() ) ) );
c360_test_assert( 900 === c360_odoo_export_order( $order, $job ), 'untaxed WooCommerce order explicitly clears Odoo product taxes and reconciles' );

$remote_order['amount_total'] += 28000; // Simulate Odoo applying its default 10% VAT to both products.
$calls_before_replay = count( $order_calls );
c360_test_assert( c360_test_sync_error( static function () use ( $order, $job ) {
    c360_odoo_export_order( $order, $job );
}, 'reconciliation_order_values', false )
    && ! array_intersect( array( 'sale.order/create', 'sale.order/write' ), array_slice( $order_calls, $calls_before_replay ) ),
    'default Odoo VAT added to an untaxed WooCommerce order stops replay without creating or updating a quotation' );
