<?php
/**
 * Plugin Name: CellphoneS C360 WooCommerce
 * Description: Connects WooCommerce order creation and updates with Frappe C360.
 * Version: 1.1.1
 */

defined('ABSPATH') || exit;

function c360_woocommerce_order_topic($topic) {
    return in_array($topic, ['order.created', 'order.updated'], true);
}

function c360_woocommerce_is_destination($url) {
    return defined('C360_WOOCOMMERCE_WEBHOOK_URL') && C360_WOOCOMMERCE_WEBHOOK_URL === $url;
}

add_action('woocommerce_after_checkout_validation', function ($data, $errors) {
    if (!defined('C360_WOOCOMMERCE_WEBHOOK_URL') || C360_WOOCOMMERCE_WEBHOOK_URL === '') {
        return;
    }
    $phone = preg_replace('/[\s.()\-]/', '', $data['billing_phone'] ?? '');
    if ($phone !== '' && !preg_match('/^(?:0|\+?84)(?:[35789][0-9]{8}|2[0-9]{9})$/D', $phone)) {
        $errors->add('billing_phone', 'Vui lòng nhập số điện thoại di động hoặc cố định hợp lệ tại Việt Nam.');
    }
}, 10, 2);

add_filter('woocommerce_webhook_http_args', function ($args, $order_id, $webhook_id) {
    $webhook = wc_get_webhook($webhook_id);
    if (!$webhook || !c360_woocommerce_order_topic($webhook->get_topic())
        || !c360_woocommerce_is_destination($webhook->get_delivery_url())) {
        return $args;
    }

    $args['redirection'] = 0;
    if ($order_id === null) {
        $body = '{"ping":true}';
        $args['body'] = $body;
        $args['headers']['Content-Type'] = 'application/json';
        $args['headers']['X-WC-Webhook-Topic'] = 'c360.ping';
        $args['headers']['X-WC-Webhook-Signature'] = $webhook->generate_signature($body);
    }
    return $args;
}, 10, 3);

add_filter('woocommerce_webhook_payload', function ($payload, $resource, $order_id, $webhook_id) {
    $webhook = wc_get_webhook($webhook_id);
    if ($resource !== 'order' || !$webhook || !c360_woocommerce_order_topic($webhook->get_topic())
        || !c360_woocommerce_is_destination($webhook->get_delivery_url()) || !is_array($payload)
        || empty($payload['id'])) {
        return $payload;
    }

    // WooCommerce may populate date_paid as soon as a COD order enters processing.
    $order = wc_get_order($order_id);
    if ($order) {
        $explicit_payment = (bool) $order->get_meta('_c360_payment_confirmed_at');
        $gateway_transaction = $order->get_payment_method() !== 'cod'
            && $order->get_date_paid() && $order->get_transaction_id();
        $payload['c360_payment_confirmed'] = (float) $order->get_total() > 0
            && ($explicit_payment || (bool) $gateway_transaction);
    }
    return $payload;
}, 10, 4);

add_action('woocommerce_payment_complete', function ($order_id) {
    $order = wc_get_order($order_id);
    // COD requires the staff collection action. WooCommerce can also call
    // payment_complete at checkout for zero-total COD orders.
    if ($order && $order->get_payment_method() !== 'cod' && (float) $order->get_total() > 0) {
        c360_woocommerce_record_payment($order);
    }
});

function c360_woocommerce_record_payment($order) {
    if (!$order->get_meta('_c360_payment_confirmed_at')) {
        $order->update_meta_data('_c360_payment_confirmed_at', gmdate('c'));
        $order->save();
    }
}

add_filter('woocommerce_order_actions', function ($actions, $order = null) {
    $order = $order ?: ($GLOBALS['theorder'] ?? null);
    if ($order instanceof WC_Order && $order->get_payment_method() === 'cod' && (float) $order->get_total() > 0
        && $order->has_status(['processing', 'completed', 'on-hold'])
        && !$order->get_meta('_c360_payment_confirmed_at')) {
        $actions['c360_confirm_cod'] = 'C360 Mobile: Xác nhận đã thu tiền COD';
    }
    return $actions;
}, 10, 2);

add_action('woocommerce_order_action_c360_confirm_cod', function ($order) {
    if ($order->get_payment_method() === 'cod' && (float) $order->get_total() > 0
        && $order->has_status(['processing', 'completed', 'on-hold'])
        && current_user_can('edit_shop_order', $order->get_id())) {
        c360_woocommerce_record_payment($order);
    }
});

function c360_woocommerce_local_url($url) {
    return c360_woocommerce_is_destination($url) && in_array($url, [
        'http://127.0.0.1:8000/api/method/cellphones_c360.api.woocommerce.order_created',
        'http://crm.localhost:8000/api/method/cellphones_c360.api.woocommerce.order_created',
        'http://crm.localhost:8001/api/method/cellphones_c360.api.woocommerce.order_created',
    ], true);
}

add_filter('http_request_host_is_external', function ($external, $host, $url) {
    return c360_woocommerce_local_url($url) || $external;
}, 10, 3);

add_filter('http_allowed_safe_ports', function ($ports, $host, $url) {
    if (c360_woocommerce_local_url($url)) {
        $ports[] = wp_parse_url($url, PHP_URL_PORT);
    }
    return $ports;
}, 10, 3);

add_filter('http_request_args', function ($args, $url) {
    if (c360_woocommerce_local_url($url) && wp_parse_url($url, PHP_URL_HOST) === '127.0.0.1') {
        $args['headers']['Host'] = 'crm.localhost:8000';
    }
    return $args;
}, 10, 2);
