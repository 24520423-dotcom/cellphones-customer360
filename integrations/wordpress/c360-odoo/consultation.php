<?php

defined( 'ABSPATH' ) || exit;

function c360_odoo_render_consultation( $attributes ) {
    $attributes = shortcode_atts( array( 'product_id' => 0 ), $attributes );
    $product = function_exists( 'wc_get_product' ) && $attributes['product_id']
        ? wc_get_product( absint( $attributes['product_id'] ) ) : null;
    $product_name = $product && 'publish' === $product->get_status() ? $product->get_name() : '';
    $status = isset( $_GET['c360_form'] ) && is_string( $_GET['c360_form'] )
        ? sanitize_key( wp_unslash( $_GET['c360_form'] ) ) : '';
    $retry = isset( $_GET['c360_retry'] ) && is_string( $_GET['c360_retry'] )
        ? wp_unslash( $_GET['c360_retry'] ) : '';
    $reference = c360_odoo_valid_lead_reference( $retry ) ? $retry : 'wp:' . wp_generate_uuid4();
    ob_start();
    ?>
    <div class="c360-consultation-form" style="max-width:620px;margin:24px auto;padding:24px;border:1px solid #ddd;border-radius:12px;background:#fff;color:#222">
      <?php if ( 'success' === $status ) : ?>
        <p role="status" style="color:#16743c">Yêu cầu tư vấn đã được tiếp nhận. Chúng tôi sẽ liên hệ khi có thể.</p>
      <?php elseif ( 'error' === $status ) : ?>
        <p role="alert" style="color:#a11">Chưa gửi được yêu cầu. Vui lòng thử lại sau.</p>
      <?php elseif ( 'invalid' === $status ) : ?>
        <p role="alert" style="color:#a11">Thông tin chưa hợp lệ. Vui lòng kiểm tra lại.</p>
      <?php elseif ( 'limit' === $status ) : ?>
        <p role="alert" style="color:#a11">Đã gửi quá nhiều yêu cầu. Vui lòng thử lại sau.</p>
      <?php endif; ?>
      <h3>Đăng ký tư vấn sản phẩm</h3>
      <form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>">
        <input type="hidden" name="action" value="c360_submit_consultation">
        <input type="hidden" name="source_record_id" value="<?php echo esc_attr( $reference ); ?>">
        <?php wp_nonce_field( 'c360_consultation_submit', 'c360_consultation_nonce' ); ?>
        <label>Họ và tên *<input required maxlength="140" type="text" name="customer_name" autocomplete="name" style="width:100%;margin:5px 0 14px;padding:9px"></label>
        <label>Số điện thoại *<input required maxlength="32" type="tel" name="phone_number" autocomplete="tel" style="width:100%;margin:5px 0 14px;padding:9px"></label>
        <label>Email<input maxlength="140" type="email" name="email" autocomplete="email" style="width:100%;margin:5px 0 14px;padding:9px"></label>
        <label>Sản phẩm quan tâm *<input required maxlength="140" type="text" name="interested_product" value="<?php echo esc_attr( $product_name ); ?>" style="width:100%;margin:5px 0 14px;padding:9px"></label>
        <label>Ghi chú tư vấn<textarea maxlength="2000" name="consultation_note" rows="3" style="width:100%;margin:5px 0 14px;padding:9px"></textarea></label>
        <p style="position:absolute;left:-10000px" aria-hidden="true"><label>Website <input type="text" name="c360_website" tabindex="-1" autocomplete="off"></label></p>
        <label><input type="checkbox" name="marketing_consent" value="1"> Tôi đồng ý nhận thông tin tiếp thị hoặc khuyến mãi (không bắt buộc).</label>
        <p><button type="submit" style="margin-top:16px;padding:12px 18px;background:#b71928;border:0;color:#fff;border-radius:6px;cursor:pointer">Gửi yêu cầu tư vấn</button></p>
      </form>
    </div>
    <?php
    return ob_get_clean();
}

function c360_odoo_register_consultation() {
    if ( ! c360_odoo_enabled( 'consultation' ) ) {
        return;
    }
    add_shortcode( 'c360_consultation_form', 'c360_odoo_render_consultation' );
    foreach ( array( 'admin_post_nopriv_', 'admin_post_' ) as $prefix ) {
        $hook = $prefix . 'c360_submit_consultation';
        remove_action( $hook, 'c360_consultation_submit' );
        add_action( $hook, 'c360_odoo_submit_consultation' );
    }
}

function c360_odoo_valid_lead_reference( $value ) {
    return 1 === preg_match( '/^wp:[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/iD', $value );
}

function c360_odoo_consultation_result( $status, $reference = '' ) {
    $target = remove_query_arg( array( 'c360_form', 'c360_retry' ), wp_get_referer() ?: home_url( '/' ) );
    $params = array( 'c360_form' => $status );
    if ( c360_odoo_valid_lead_reference( $reference ) ) {
        $params['c360_retry'] = rawurlencode( $reference );
    }
    wp_safe_redirect( add_query_arg( $params, $target ), 303 );
    exit;
}

function c360_odoo_consultation_input( $post ) {
    $read = static function ( $field ) use ( $post ) {
        return isset( $post[ $field ] ) && is_string( $post[ $field ] ) ? wp_unslash( $post[ $field ] ) : '';
    };
    $reference = strtolower( sanitize_text_field( $read( 'source_record_id' ) ) );
    $name = sanitize_text_field( $read( 'customer_name' ) );
    $phone = sanitize_text_field( $read( 'phone_number' ) );
    $email = sanitize_text_field( $read( 'email' ) );
    $product = sanitize_text_field( $read( 'interested_product' ) );
    $note = sanitize_textarea_field( $read( 'consultation_note' ) );
    if ( ! c360_odoo_valid_lead_reference( $reference )
        || ! preg_match( '/^.{1,140}$/uD', $name ) || ! preg_match( '/^.{1,140}$/uD', $product )
        || strlen( $phone ) > 32 || '' === c360_odoo_normalize_phone( $phone )
        || ! preg_match( '/^.{0,2000}$/usD', $note )
        || ( '' !== $email && ( strlen( $email ) > 140 || ! is_email( $email ) ) ) ) {
        return null;
    }
    return array(
        'event' => 'c360.consultation',
        'source_record_id' => $reference,
        'customer_name' => $name,
        'phone_number' => c360_odoo_normalize_phone( $phone ),
        'email' => strtolower( $email ),
        'interested_product' => $product,
        'consultation_note' => $note,
        'marketing_consent' => '1' === $read( 'marketing_consent' ),
    );
}

function c360_odoo_submit_consultation() {
    $token = $_POST['c360_consultation_nonce'] ?? null;
    if ( ! is_string( $token ) || ! wp_verify_nonce( sanitize_text_field( wp_unslash( $token ) ), 'c360_consultation_submit' ) ) {
        wp_die( 'Invalid form token.', 'Forbidden', array( 'response' => 403 ) );
    }
    if ( ! empty( $_POST['c360_website'] ) ) {
        c360_odoo_consultation_result( 'success' );
    }

    $ip = sanitize_text_field( $_SERVER['REMOTE_ADDR'] ?? 'unknown' );
    $rate_key = 'c360_form_' . substr( hash_hmac( 'sha256', $ip, wp_salt() ), 0, 32 );
    $count = (int) get_transient( $rate_key );
    if ( $count >= 10 ) {
        c360_odoo_consultation_result( 'limit' );
    }
    set_transient( $rate_key, $count + 1, HOUR_IN_SECONDS );

    $payload = c360_odoo_consultation_input( $_POST );
    $reference = $_POST['source_record_id'] ?? '';
    if ( ! $payload ) {
        c360_odoo_consultation_result( 'invalid', is_string( $reference ) ? wp_unslash( $reference ) : '' );
    }
    $reference = $payload['source_record_id'];
    try {
        c360_odoo_webhook_url();
    } catch ( C360_Odoo_Sync_Error $error ) {
        c360_odoo_consultation_result( 'error', $reference );
    }
    if ( ! c360_odoo_enqueue( 'consultation', $reference, 0, $payload ) ) {
        c360_odoo_consultation_result( 'error', $reference );
    }
    c360_odoo_consultation_result( 'success' );
}
