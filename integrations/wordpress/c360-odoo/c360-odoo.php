<?php
/**
 * Plugin Name: CellphoneS C360 Odoo Integration
 * Description: Đồng bộ yêu cầu tư vấn và đơn WooCommerce sang Odoo.
 * Version: 1.0.0
 * Requires PHP: 8.0
 * Requires at least: 6.4
 */

defined( 'ABSPATH' ) || exit;

require_once __DIR__ . '/transport.php';
require_once __DIR__ . '/queue.php';
require_once __DIR__ . '/consultation.php';
require_once __DIR__ . '/orders.php';

function c360_odoo_setting( $name, $default = '' ) {
    $constant = 'C360_ODOO_' . $name;
    return defined( $constant ) ? constant( $constant ) : $default;
}

function c360_odoo_enabled( $kind ) {
    return true === c360_odoo_setting( strtoupper( $kind ) . '_ENABLED', false );
}

function c360_odoo_normalize_phone( $value ) {
    $phone = preg_replace( '/[\s().-]+/', '', trim( (string) $value ) );
    if ( preg_match( '/^(?:0|\+?84)((?:[35789][0-9]{8}|2[0-9]{9}))$/D', $phone, $match ) ) {
        return '+84' . $match[1];
    }
    return '';
}

add_action( 'init', 'c360_odoo_register_consultation', 20 );
register_activation_hook( __FILE__, 'c360_odoo_install_queue' );
register_deactivation_hook( __FILE__, function () {
    wp_clear_scheduled_hook( 'c360_odoo_process_queue' );
} );

if ( is_admin() ) {
    require_once __DIR__ . '/admin.php';
}
