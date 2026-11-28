<?php
/**
 * Plugin Name: CellphoneS C360 WooCommerce
 * Description: Enables the WooCommerce Order Created webhook setup ping for Frappe C360.
 * Version: 1.0.0
 */

defined( 'ABSPATH' ) || exit;

add_filter( 'woocommerce_webhook_http_args', 'c360_woocommerce_sign_ping', 10, 3 );

function c360_woocommerce_sign_ping( $args, $order_id, $webhook_id ) {
	if ( null !== $order_id || ! defined( 'C360_WOOCOMMERCE_WEBHOOK_URL' ) ) {
		return $args;
	}

	$webhook = wc_get_webhook( $webhook_id );
	if ( ! $webhook || 'order.created' !== $webhook->get_topic()
		|| C360_WOOCOMMERCE_WEBHOOK_URL !== $webhook->get_delivery_url() ) {
		return $args;
	}

	$body = '{"ping":true}';
	$args['body'] = $body;
	$args['redirection'] = 0;
	$args['headers']['Content-Type'] = 'application/json';
	$args['headers']['X-WC-Webhook-Topic'] = 'c360.ping';
	$args['headers']['X-WC-Webhook-Signature'] = $webhook->generate_signature( $body );
	return $args;
}
