<?php

defined( 'ABSPATH' ) || exit;

function c360_odoo_queue_table() {
    global $wpdb;
    return $wpdb->prefix . 'c360_odoo_queue';
}

function c360_odoo_install_queue() {
    global $wpdb;
    require_once ABSPATH . 'wp-admin/includes/upgrade.php';
    $table = c360_odoo_queue_table();
    $charset = $wpdb->get_charset_collate();
    dbDelta( "CREATE TABLE $table (
        id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
        kind varchar(20) NOT NULL,
        reference varchar(100) NOT NULL,
        order_id bigint(20) unsigned NOT NULL DEFAULT 0,
        payload longtext NOT NULL,
        status varchar(20) NOT NULL DEFAULT 'pending',
        attempts int unsigned NOT NULL DEFAULT 0,
        revision bigint(20) unsigned NOT NULL DEFAULT 1,
        remote_id bigint(20) unsigned NOT NULL DEFAULT 0,
        last_code varchar(190) NOT NULL DEFAULT '',
        next_at datetime NOT NULL,
        updated_at datetime NOT NULL,
        PRIMARY KEY  (id),
        UNIQUE KEY kind_reference (kind,reference),
        KEY due (kind,status,next_at)
    ) $charset;" );
    if ( ! wp_next_scheduled( 'c360_odoo_process_queue' ) ) {
        wp_schedule_event( time() + MINUTE_IN_SECONDS, 'c360_odoo_minute', 'c360_odoo_process_queue' );
    }
}

add_filter( 'cron_schedules', function ( $schedules ) {
    $schedules['c360_odoo_minute'] = array( 'interval' => MINUTE_IN_SECONDS, 'display' => 'C360 Odoo (1 phút)' );
    return $schedules;
} );

function c360_odoo_enqueue( $kind, $reference, $order_id = 0, $payload = array() ) {
    global $wpdb;
    $table = c360_odoo_queue_table();
    $body = $payload ? wp_json_encode( $payload, JSON_UNESCAPED_UNICODE ) : '';
    if ( ! is_string( $body ) ) {
        return false;
    }
    $now = gmdate( 'Y-m-d H:i:s' );
    // A submitted Lead payload is immutable. An order notification signals that WooCommerce has newer data.
    $update = 'consultation' === $kind
        ? 'id = id'
        : "revision = revision + 1, status = 'pending', attempts = 0, last_code = '', next_at = VALUES(next_at), updated_at = VALUES(updated_at)";
    $suppressed = $wpdb->suppress_errors( true );
    try {
        return false !== $wpdb->query( $wpdb->prepare(
            "INSERT INTO $table (kind,reference,order_id,payload,next_at,updated_at)
             VALUES (%s,%s,%d,%s,%s,%s) ON DUPLICATE KEY UPDATE $update",
            $kind, $reference, $order_id, $body, $now, $now
        ) );
    } finally {
        $wpdb->suppress_errors( $suppressed );
    }
}

add_action( 'c360_odoo_process_queue', 'c360_odoo_process_queue' );
function c360_odoo_process_queue() {
    if ( ! c360_odoo_enabled( 'consultation' ) && ! c360_odoo_enabled( 'orders' ) ) {
        return;
    }
    global $wpdb;
    $table = c360_odoo_queue_table();
    // The mutex covers contact lookups and writes for all orders from this WordPress site.
    $lock = 'c360_odoo_' . md5( DB_NAME . ':' . $table );
    if ( 1 !== (int) $wpdb->get_var( $wpdb->prepare( 'SELECT GET_LOCK(%s, 0)', $lock ) ) ) {
        return;
    }
    try {
        foreach ( array( 'consultation', 'orders' ) as $kind ) {
            if ( ! c360_odoo_enabled( $kind ) ) {
                continue;
            }
            $job = $wpdb->get_row( $wpdb->prepare(
                "SELECT * FROM $table WHERE kind = %s AND status IN ('pending','retry') AND next_at <= %s
                 ORDER BY next_at, id LIMIT 1",
                $kind, gmdate( 'Y-m-d H:i:s' )
            ) );
            if ( $job ) {
                c360_odoo_process_job( $job );
            }
        }
    } finally {
        $wpdb->get_var( $wpdb->prepare( 'SELECT RELEASE_LOCK(%s)', $lock ) );
    }
}

function c360_odoo_process_job( $job ) {
    global $wpdb;
    $attempts = (int) $job->attempts + 1;
    $changes = array( 'attempts' => $attempts, 'updated_at' => gmdate( 'Y-m-d H:i:s' ) );
    try {
        if ( 'consultation' === $job->kind ) {
            $payload = json_decode( $job->payload, true );
            if ( ! is_array( $payload ) || $job->reference !== ( $payload['source_record_id'] ?? null ) ) {
                throw new C360_Odoo_Sync_Error( 'invalid_saved_payload' );
            }
            $remote_id = c360_odoo_send_consultation( $payload );
            $changes['payload'] = '';
        } else {
            $remote_id = c360_odoo_send_order( $job );
        }
        $changes += array( 'status' => 'synced', 'remote_id' => $remote_id, 'last_code' => '' );
    } catch ( C360_Odoo_Sync_Error $error ) {
        $retry = $error->retry && $attempts < 8;
        $delay = min( HOUR_IN_SECONDS, MINUTE_IN_SECONDS * 2 ** ( $attempts - 1 ) );
        $changes += array(
            'status' => $retry ? 'retry' : 'failed',
            'last_code' => $error->reason,
            'next_at' => gmdate( 'Y-m-d H:i:s', time() + $delay ),
        );
    } catch ( Throwable $error ) {
        $changes += array( 'status' => 'failed', 'last_code' => 'internal_error:' . get_class( $error ) );
    }
    // A new order event can arrive while a request is in flight. Its revision must remain pending.
    $wpdb->update( c360_odoo_queue_table(), $changes, array( 'id' => (int) $job->id, 'revision' => (int) $job->revision ) );
}
