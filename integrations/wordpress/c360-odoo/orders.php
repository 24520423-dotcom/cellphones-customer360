<?php

defined( 'ABSPATH' ) || exit;

add_action( 'before_woocommerce_init', function () {
    if ( class_exists( \Automattic\WooCommerce\Utilities\FeaturesUtil::class ) ) {
        \Automattic\WooCommerce\Utilities\FeaturesUtil::declare_compatibility( 'custom_order_tables', __DIR__ . '/c360-odoo.php', true );
    }
} );

add_action( 'init', function () {
    if ( ! c360_odoo_enabled( 'orders' ) || ! class_exists( 'WooCommerce' ) ) {
        return;
    }
    add_action( 'woocommerce_checkout_order_created', 'c360_odoo_enqueue_order' );
    add_action( 'woocommerce_store_api_checkout_order_processed', 'c360_odoo_enqueue_order' );
    add_action( 'woocommerce_order_status_changed', 'c360_odoo_order_status_changed', 10, 4 );
    add_action( 'woocommerce_payment_complete', 'c360_odoo_order_payment_complete' );
    add_filter( 'woocommerce_order_actions', 'c360_odoo_order_actions', 10, 2 );
    add_action( 'woocommerce_order_action_c360_odoo_confirm_cod', 'c360_odoo_confirm_cod' );
    add_action( 'woocommerce_order_action_c360_odoo_sync', function ( $order ) {
        if ( current_user_can( 'edit_shop_order', $order->get_id() ) ) {
            c360_odoo_enqueue_order( $order );
        }
    } );
    add_action( 'woocommerce_after_checkout_validation', function ( $data, $errors ) {
        $phone = trim( $data['billing_phone'] ?? '' );
        if ( '' !== $phone && '' === c360_odoo_normalize_phone( $phone ) ) {
            $errors->add( 'billing_phone', 'Vui lòng nhập số điện thoại di động hoặc cố định hợp lệ tại Việt Nam.' );
        }
    }, 10, 2 );
} );

function c360_odoo_order_reference( $order_id ) {
    $store = (string) c360_odoo_setting( 'STORE_ID' );
    return preg_match( '/^[a-z0-9][a-z0-9_-]{0,31}$/D', $store ) ? "woocommerce:$store:$order_id" : '';
}

function c360_odoo_enqueue_order( $order, $known_only = false ) {
    if ( ! $order instanceof WC_Order || in_array( $order->get_status(), array( 'checkout-draft', 'auto-draft', 'trash' ), true ) ) {
        return;
    }
    $id = $order->get_id();
    $reference = c360_odoo_order_reference( $id );
    if ( $known_only && $reference ) {
        global $wpdb;
        $table = c360_odoo_queue_table();
        if ( ! $wpdb->get_var( $wpdb->prepare( "SELECT id FROM $table WHERE kind = 'orders' AND reference = %s", $reference ) ) ) {
            return;
        }
    }
    if ( ! $reference || ! c360_odoo_enqueue( 'orders', $reference, $id ) ) {
        wc_get_logger()->error( 'C360 Odoo queue insert failed for WooCommerce order ' . (int) $id, array( 'source' => 'c360-odoo' ) );
    }
}

function c360_odoo_order_status_changed( $id, $old, $new, $order ) {
    c360_odoo_enqueue_order( $order, true );
}

function c360_odoo_order_actions( $actions, $order = null ) {
    $order = $order ?: ( $GLOBALS['theorder'] ?? null );
    if ( $order instanceof WC_Order ) {
        $actions['c360_odoo_sync'] = 'C360 Odoo: Đồng bộ đơn hàng';
        if ( c360_odoo_can_confirm_cod( $order ) && ! $order->get_meta( '_c360_payment_confirmed_at' ) ) {
            $actions['c360_odoo_confirm_cod'] = 'C360 Mobile: Xác nhận đã thu tiền COD';
        }
    }
    return $actions;
}

function c360_odoo_can_confirm_cod( $order ) {
    return 'cod' === $order->get_payment_method() && (float) $order->get_total() > 0
        && $order->has_status( array( 'processing', 'completed', 'on-hold' ) );
}

function c360_odoo_confirm_cod( $order ) {
    if ( c360_odoo_can_confirm_cod( $order ) && current_user_can( 'edit_shop_order', $order->get_id() ) ) {
        c360_odoo_record_payment( $order );
        c360_odoo_enqueue_order( $order, true );
    }
}

function c360_odoo_order_payment_complete( $id ) {
    $order = wc_get_order( $id );
    if ( $order && 'cod' !== $order->get_payment_method() && (float) $order->get_total() > 0 ) {
        c360_odoo_record_payment( $order );
        c360_odoo_enqueue_order( $order, true );
    }
}

function c360_odoo_record_payment( $order ) {
    if ( ! $order->get_meta( '_c360_payment_confirmed_at' ) ) {
        $order->update_meta_data( '_c360_payment_confirmed_at', gmdate( 'c' ) );
        $order->save_meta_data();
    }
}

function c360_odoo_payment_values( $order ) {
    $marker = $order->get_meta( '_c360_payment_confirmed_at' );
    $confirmed = is_string( $marker ) && preg_match( '/^\d{4}-\d{2}-\d{2}T/', $marker ) ? strtotime( $marker ) : false;
    $date_paid = $order->get_date_paid();
    if ( ! $confirmed && 'cod' !== $order->get_payment_method() && $date_paid && $order->get_transaction_id() ) {
        $confirmed = $date_paid->getTimestamp();
    }
    $paid = $confirmed && (float) $order->get_total() > 0;
    return array(
        'x_studio_ma_cong_thanh_toan' => $order->get_payment_method() ?: false,
        'x_studio_ten_cong_thanh_toan' => wp_strip_all_tags( $order->get_payment_method_title() ) ?: false,
        'x_studio_woocommerce_a_ghi_nhan_thu_tien' => (bool) $paid,
        'x_studio_thoi_iem_woocommerce_ghi_nhan_thu_tien' => $paid ? gmdate( 'Y-m-d H:i:s', $confirmed ) : false,
        'x_studio_trang_thai_woocommerce' => $order->get_status(),
    );
}

function c360_odoo_partner_id( C360_Odoo_API $api, WC_Order $order ) {
    $email = strtolower( trim( $order->get_billing_email() ) );
    if ( ! is_email( $email ) ) {
        throw new C360_Odoo_Sync_Error( 'invalid_billing_email' );
    }
    // Search through surrounding whitespace in existing records, then compare the full normalized email.
    $domain = array( array( 'email', 'ilike', addcslashes( $email, '\\%_' ) ) );
    $candidates = $api->search( 'res.partner', $domain, array( 'id', 'email', 'active' ), 101, array( 'active_test' => false ) );
    if ( count( $candidates ) > 100 ) {
        throw new C360_Odoo_Sync_Error( 'too_many_partner_matches' );
    }
    $matches = array_values( array_filter( $candidates, static function ( $candidate ) use ( $email ) {
        return $email === strtolower( trim( (string) ( $candidate['email'] ?? '' ) ) );
    } ) );
    if ( count( $matches ) > 1 ) {
        throw new C360_Odoo_Sync_Error( 'multiple_partner_matches' );
    }
    if ( $matches ) {
        if ( empty( $matches[0]['active'] ) ) {
            throw new C360_Odoo_Sync_Error( 'archived_partner_email' );
        }
        return (int) $matches[0]['id'];
    }

    $name = trim( $order->get_formatted_billing_full_name() );
    if ( '' === $name ) {
        throw new C360_Odoo_Sync_Error( 'missing_billing_name' );
    }
    $values = array(
        'name' => $name,
        'email' => $email,
        'phone' => c360_odoo_normalize_phone( $order->get_billing_phone() ) ?: false,
        'street' => $order->get_billing_address_1() ?: false,
        'street2' => $order->get_billing_address_2() ?: false,
        'city' => $order->get_billing_city() ?: false,
        'zip' => $order->get_billing_postcode() ?: false,
    );
    if ( $order->get_billing_country() ) {
        $countries = $api->search( 'res.country', array( array( 'code', '=', $order->get_billing_country() ) ), array( 'id' ), 2 );
        if ( 1 !== count( $countries ) ) {
            throw new C360_Odoo_Sync_Error( 'billing_country_unmapped' );
        }
        $values['country_id'] = (int) $countries[0]['id'];
    }
    return $api->create( 'res.partner', $values );
}

function c360_odoo_many2one_id( $value ) {
    return (int) ( is_array( $value ) ? ( $value[0] ?? 0 ) : $value );
}

function c360_odoo_order_currency( C360_Odoo_API $api, WC_Order $order, $pricelist ) {
    $rows = $api->search( 'product.pricelist', array( array( 'id', '=', $pricelist ) ), array( 'currency_id', 'company_id', 'active' ), 1 );
    $row = $rows[0] ?? array();
    $company = c360_odoo_many2one_id( $row['company_id'] ?? false );
    $currency = c360_odoo_many2one_id( $row['currency_id'] ?? false );
    if ( empty( $row['active'] ) || ! $currency || ( $company && $company !== $api->company ) ) {
        throw new C360_Odoo_Sync_Error( 'pricelist_inactive_or_wrong_company' );
    }
    $rows = $api->search( 'res.currency', array( array( 'id', '=', $currency ) ), array( 'id', 'name', 'rounding' ), 1 );
    $row = $rows[0] ?? array();
    if ( $order->get_currency() !== ( $row['name'] ?? '' ) || (float) ( $row['rounding'] ?? 0 ) <= 0 ) {
        throw new C360_Odoo_Sync_Error( 'order_currency_mismatch' );
    }
    return $row;
}

function c360_odoo_order_lines( WC_Order $order ) {
    $lines = array();
    foreach ( $order->get_items( array( 'line_item', 'shipping', 'fee' ) ) as $item ) {
        $kind = $item->get_type();
        $net = (float) $item->get_total();
        if ( 'line_item' === $kind ) {
            $product = $item->get_product();
            $sku = $product ? (string) $product->get_sku( 'edit' ) : '';
            $quantity = (float) $item->get_quantity();
            $subtotal = (float) $item->get_subtotal();
            if ( $quantity <= 0 || $subtotal < 0 || $net < 0 || $subtotal < $net ) {
                throw new C360_Odoo_Sync_Error( 'unsupported_line_amount:' . $item->get_id() );
            }
        } else {
            $sku = trim( (string) c360_odoo_setting( 'shipping' === $kind ? 'SHIPPING_SKU' : 'FEE_SKU' ) );
            $quantity = 1.0;
            $subtotal = $net;
            if ( 0.0 === $net && 0.0 === (float) $item->get_total_tax() ) {
                continue;
            }
        }
        $taxes = $item->get_taxes();
        $lines[] = array(
            'item_id' => $item->get_id(),
            'kind' => $kind,
            'product_id' => 'line_item' === $kind ? $item->get_product_id() : 0,
            'variation_id' => 'line_item' === $kind ? $item->get_variation_id() : 0,
            'sku' => $sku,
            'name' => $item->get_name(),
            'quantity' => $quantity,
            'subtotal' => $subtotal,
            'net' => $net,
            'tax' => (float) $item->get_total_tax(),
            'rates' => array_map( 'floatval', $taxes['total'] ?? array() ),
        );
    }
    if ( ! $order->get_items( 'line_item' ) ) {
        throw new C360_Odoo_Sync_Error( 'order_without_products' );
    }
    return $lines;
}

function c360_odoo_line_commands( C360_Odoo_API $api, array $lines ) {
    foreach ( $lines as $line ) {
        if ( '' === $line['sku'] ) {
            throw new C360_Odoo_Sync_Error( 'missing_woocommerce_sku:' . $line['item_id'] );
        }
    }
    $skus = array_values( array_unique( array_column( $lines, 'sku' ) ) );
    $products = array();
    foreach ( array_chunk( $skus, 50 ) as $batch ) {
        $rows = $api->search( 'product.product', array(
            array( 'default_code', 'in', $batch ), array( 'active', '=', true ), array( 'sale_ok', '=', true ),
        ), array( 'id', 'default_code', 'company_id', 'type' ), 501 );
        if ( count( $rows ) > 500 ) {
            throw new C360_Odoo_Sync_Error( 'too_many_product_matches' );
        }
        foreach ( $rows as $row ) {
            $company = c360_odoo_many2one_id( $row['company_id'] );
            if ( ! $company || $company === $api->company ) {
                $products[ $row['default_code'] ][] = $row;
            }
        }
    }
    $commands = array();
    $tax_map = c360_odoo_setting( 'TAX_MAP', array() );
    foreach ( $lines as $line ) {
        $matches = $products[ $line['sku'] ] ?? array();
        if ( 1 !== count( $matches ) ) {
            throw new C360_Odoo_Sync_Error( ( $matches ? 'ambiguous_odoo_sku:' : 'missing_odoo_sku:' ) . $line['item_id'] );
        }
        if ( 'line_item' !== $line['kind'] && 'service' !== $matches[0]['type'] ) {
            throw new C360_Odoo_Sync_Error( 'fee_or_shipping_sku_not_service:' . $line['item_id'] );
        }
        $tax_ids = array();
        foreach ( $line['rates'] as $rate => $amount ) {
            if ( 0.0 === $amount ) {
                continue;
            }
            $tax = (int) ( $tax_map[ $rate ] ?? 0 );
            if ( $tax < 1 || in_array( $tax, $tax_ids, true ) ) {
                throw new C360_Odoo_Sync_Error( 'unmapped_or_repeated_tax:' . $rate );
            }
            $tax_ids[] = $tax;
        }
        if ( $line['tax'] && ! $tax_ids ) {
            throw new C360_Odoo_Sync_Error( 'missing_line_tax:' . $line['item_id'] );
        }
        $discount = $line['subtotal'] > 0 ? 100 * ( $line['subtotal'] - $line['net'] ) / $line['subtotal'] : 0;
        $commands[] = array( 0, 0, array(
            'product_id' => (int) $matches[0]['id'],
            'name' => $line['name'],
            'product_uom_qty' => $line['quantity'],
            'price_unit' => $line['subtotal'] / $line['quantity'],
            'discount' => $discount,
            'tax_ids' => array( array( 6, 0, $tax_ids ) ),
        ) );
    }
    return $commands;
}

function c360_odoo_money_matches( $left, $right, $rounding ) {
    return is_numeric( $left ) && is_numeric( $right )
        && round( (float) $left / $rounding ) === round( (float) $right / $rounding );
}

function c360_odoo_reconcile_order_lines( C360_Odoo_API $api, $order_id, array $lines, $rounding, array $commands ) {
    $remote = $api->search( 'sale.order.line', array( array( 'order_id', '=', $order_id ) ),
        array( 'product_id', 'product_uom_qty', 'price_subtotal', 'price_total' ), count( $lines ) + 1 );
    if ( count( $remote ) !== count( $lines ) ) {
        throw new C360_Odoo_Sync_Error( 'reconciliation_line_count' );
    }
    foreach ( $lines as $index => $line ) {
        if ( $commands && c360_odoo_many2one_id( $remote[ $index ]['product_id'] ) !== $commands[ $index ][2]['product_id'] ) {
            throw new C360_Odoo_Sync_Error( 'reconciliation_line_product:' . $line['item_id'] );
        }
        if ( abs( (float) $remote[ $index ]['product_uom_qty'] - $line['quantity'] ) > 0.000001
            || ! c360_odoo_money_matches( $remote[ $index ]['price_subtotal'], $line['net'], $rounding )
            || ! c360_odoo_money_matches( $remote[ $index ]['price_total'], $line['net'] + $line['tax'], $rounding ) ) {
            throw new C360_Odoo_Sync_Error( 'reconciliation_line_amount:' . $line['item_id'] );
        }
    }
}

function c360_odoo_save_order_id( $job, $remote_id ) {
    global $wpdb;
    $wpdb->update( c360_odoo_queue_table(), array( 'remote_id' => $remote_id ), array( 'id' => (int) $job->id ) );
}

function c360_odoo_send_order( $job ) {
    if ( ! function_exists( 'wc_get_order' ) ) {
        throw new C360_Odoo_Sync_Error( 'woocommerce_inactive' );
    }
    $order = wc_get_order( (int) $job->order_id );
    if ( ! $order instanceof WC_Order || $job->reference !== c360_odoo_order_reference( $order->get_id() ) ) {
        throw new C360_Odoo_Sync_Error( 'order_missing_or_store_changed' );
    }
    return c360_odoo_export_order( $order, $job );
}

function c360_odoo_export_order( WC_Order $order, $job ) {
    $api = new C360_Odoo_API();
    $api->verify_order_schema();
    $order_number = trim( (string) $order->get_order_number() );
    if ( '' === $order_number ) {
        throw new C360_Odoo_Sync_Error( 'missing_woocommerce_order_number' );
    }
    $customer_reference = 'WC-' . $order_number;
    $pricelist = (int) c360_odoo_setting( 'PRICELIST_ID' );
    $currency = c360_odoo_order_currency( $api, $order, $pricelist );
    $rounding = (float) $currency['rounding'];
    $lines = c360_odoo_order_lines( $order );
    $economic_lines = array_map( static function ( $line ) {
        unset( $line['sku'], $line['name'] ); // Catalogue edits do not change a placed order's financial snapshot.
        return $line;
    }, $lines );
    $total = (float) $order->get_total();
    $discount = (float) $order->get_discount_total();
    $fingerprint = hash( 'sha256', wp_json_encode( array( $order->get_currency(), $total, $discount, $economic_lines ) ) );
    $payment = c360_odoo_payment_values( $order );
    $fields = array_merge( array(
        'id', 'state', 'company_id', 'currency_id', 'amount_total', 'client_order_ref',
        'x_studio_khoa_ong_bo_on_hang', 'x_studio_dau_vet_oi_chieu_on',
    ), array_keys( $payment ) );
    // Replays use the technical key. Include legacy records and flag unlinked quotations with the public number.
    $domain = array(
        '|', '|',
        array( 'x_studio_khoa_ong_bo_on_hang', '=', $job->reference ),
        array( 'client_order_ref', '=', $job->reference ),
        '&',
        array( 'client_order_ref', '=', $customer_reference ),
        array( 'x_studio_khoa_ong_bo_on_hang', '=', false ),
    );
    $existing = $api->search( 'sale.order', $domain, $fields, 2 );
    if ( count( $existing ) > 1 ) {
        throw new C360_Odoo_Sync_Error( 'duplicate_odoo_order_reference' );
    }
    $created = ! $existing;
    if ( $created ) {
        if ( $job->remote_id ) {
            throw new C360_Odoo_Sync_Error( 'saved_odoo_order_not_visible' );
        }
        if ( ! c360_odoo_money_matches( $total, array_sum( array_column( $lines, 'net' ) ) + array_sum( array_column( $lines, 'tax' ) ), $rounding ) ) {
            throw new C360_Odoo_Sync_Error( 'woocommerce_line_total_mismatch' );
        }
        $commands = c360_odoo_line_commands( $api, $lines );
        $partner_id = c360_odoo_partner_id( $api, $order );
        $remote_id = $api->create( 'sale.order', $payment + array(
            'partner_id' => $partner_id,
            'company_id' => $api->company,
            'pricelist_id' => $pricelist,
            'client_order_ref' => $customer_reference,
            'origin' => 'WooCommerce #' . $order_number,
            'x_studio_khoa_ong_bo_on_hang' => $job->reference,
            'x_studio_tong_woocommerce' => $total,
            'x_studio_giam_gia_woocommerce' => $discount,
            'x_studio_dau_vet_oi_chieu_on' => $fingerprint,
            'order_line' => $commands,
        ) );
        c360_odoo_save_order_id( $job, $remote_id );
        $existing = $api->search( 'sale.order', $domain, $fields, 2 );
        if ( 1 !== count( $existing ) || $remote_id !== (int) $existing[0]['id'] ) {
            throw new C360_Odoo_Sync_Error( 'created_order_unverified', true );
        }
    }
    $record = $existing[0];
    $remote_id = (int) $record['id'];
    $remote_key = $record['x_studio_khoa_ong_bo_on_hang'] ?? false;
    $remote_reference = $record['client_order_ref'] ?? false;
    $legacy = ! $created && ! $remote_key && $job->reference === $remote_reference;
    if ( ! $legacy && ( $job->reference !== $remote_key || $customer_reference !== $remote_reference ) ) {
        throw new C360_Odoo_Sync_Error( 'odoo_order_reference_requires_review' );
    }
    if ( ! $created ) {
        if ( $job->remote_id && (int) $job->remote_id !== $remote_id ) {
            throw new C360_Odoo_Sync_Error( 'saved_odoo_order_id_changed' );
        }
        c360_odoo_save_order_id( $job, $remote_id );
    }
    if ( $fingerprint !== $record['x_studio_dau_vet_oi_chieu_on'] ) {
        throw new C360_Odoo_Sync_Error( 'order_changed_after_sync' );
    }
    if ( ( $created && 'draft' !== $record['state'] ) || c360_odoo_many2one_id( $record['company_id'] ) !== $api->company
        || c360_odoo_many2one_id( $record['currency_id'] ) !== (int) $currency['id']
        || ! c360_odoo_money_matches( $record['amount_total'], $total, $rounding ) ) {
        throw new C360_Odoo_Sync_Error( 'reconciliation_order_values' );
    }
    if ( ! $created && ! $legacy && 'draft' === $record['state'] ) {
        $commands = c360_odoo_line_commands( $api, $lines );
    }
    c360_odoo_reconcile_order_lines( $api, $remote_id, $lines, $rounding, $commands ?? array() );
    $updates = array_diff_assoc( $payment, array_intersect_key( $record, $payment ) );
    if ( $updates && true !== $api->call( 'sale.order', 'write', array( 'ids' => array( $remote_id ), 'vals' => $updates ) ) ) {
        throw new C360_Odoo_Sync_Error( 'payment_metadata_unverified', true );
    }
    return $remote_id;
}
