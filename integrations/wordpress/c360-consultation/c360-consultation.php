<?php
/**
 * Plugin Name: CellphoneS C360 Consultation Form
 * Description: CV11 shortcode form sending timestamped signed consultations to Frappe Customer Intake.
 * Version: 1.1.0
 */

defined( 'ABSPATH' ) || exit;

/**
 * Shortcode: [c360_consultation_form]
 * Configure C360_CONSULTATION_URL and C360_CONSULTATION_SECRET in wp-config.php.
 */
add_shortcode( 'c360_consultation_form', function ( $attributes ) {
    $attributes = shortcode_atts( array( 'product_id' => 0 ), $attributes );
    $product = function_exists( 'wc_get_product' ) && $attributes['product_id']
        ? wc_get_product( absint( $attributes['product_id'] ) ) : null;
    $product_name = $product && 'publish' === $product->get_status() ? $product->get_name() : '';
    $status = isset( $_GET['c360_form'] ) && is_string( $_GET['c360_form'] )
        ? sanitize_key( wp_unslash( $_GET['c360_form'] ) ) : '';
    $retry = isset( $_GET['c360_retry'] ) && is_string( $_GET['c360_retry'] )
        ? wp_unslash( $_GET['c360_retry'] ) : '';
    $reference = c360_consultation_valid_reference( $retry ) ? $retry : 'wp:' . wp_generate_uuid4();
    ob_start();
    ?>
    <div class="c360-consultation-form" style="max-width:620px;margin:24px auto;padding:24px;border:1px solid #ddd;border-radius:12px;background:#fff;color:#222">
      <?php if ( 'success' === $status ) : ?>
        <p role="status" style="color:#16743c">Yêu cầu tư vấn đã được tiếp nhận. Chúng tôi sẽ liên hệ khi có thể.</p>
      <?php elseif ( 'review' === $status ) : ?>
        <p role="status" style="color:#76520d">Yêu cầu tư vấn đang chờ xác minh thông tin liên hệ.</p>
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
} );

function c360_consultation_valid_reference( $value ) {
    return 1 === preg_match( '/^wp:[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/iD', $value );
}

function c360_consultation_result( $status, $retry_reference = '' ) {
    $referrer = wp_get_referer();
    $target = $referrer ? $referrer : home_url( '/' );
    $target = remove_query_arg( array( 'c360_form', 'c360_retry' ), $target );
    $params = array( 'c360_form' => $status );
    if ( $retry_reference !== '' ) {
        $params['c360_retry'] = urlencode( $retry_reference );
    }
    wp_safe_redirect( add_query_arg( $params, $target ), 303 );
    exit;
}

add_action( 'admin_post_nopriv_c360_submit_consultation', 'c360_consultation_submit' );
add_action( 'admin_post_c360_submit_consultation', 'c360_consultation_submit' );
function c360_consultation_submit() {
    if ( ! isset( $_POST['c360_consultation_nonce'] ) || ! is_string( $_POST['c360_consultation_nonce'] )
        || ! wp_verify_nonce( sanitize_text_field( wp_unslash( $_POST['c360_consultation_nonce'] ) ), 'c360_consultation_submit' ) ) {
        wp_die( 'Invalid form token.', 'Forbidden', array( 'response' => 403 ) );
    }

    if ( ! empty( $_POST['c360_website'] ) ) {
        c360_consultation_result( 'success' ); // silent honeypot
    }
    if ( ! defined( 'C360_CONSULTATION_URL' ) || ! defined( 'C360_CONSULTATION_SECRET' )
        || strlen( C360_CONSULTATION_SECRET ) < 32 ) {
        error_log( 'CV11 consultation: configuration missing' );
        c360_consultation_result( 'error' );
    }

    $ip = isset( $_SERVER['REMOTE_ADDR'] ) ? sanitize_text_field( $_SERVER['REMOTE_ADDR'] ) : 'unknown';
    $rate_key = 'c360_form_' . substr( hash_hmac( 'sha256', $ip, wp_salt() ), 0, 32 );
    $count = (int) get_transient( $rate_key );
    if ( $count >= 10 ) {
        c360_consultation_result( 'limit' );
    }
    set_transient( $rate_key, $count + 1, HOUR_IN_SECONDS );

    $get = function ( $name ) {
        return isset( $_POST[ $name ] ) && is_string( $_POST[ $name ] )
            ? sanitize_text_field( wp_unslash( $_POST[ $name ] ) )
            : '';
    };
    $reference = $get( 'source_record_id' );
    $name = $get( 'customer_name' );
    $phone = $get( 'phone_number' );
    $email = $get( 'email' );
    $product = $get( 'interested_product' );
    $note = isset( $_POST['consultation_note'] ) && is_string( $_POST['consultation_note'] )
        ? sanitize_textarea_field( wp_unslash( $_POST['consultation_note'] ) ) : '';

    $phone_digits = preg_replace( '/[\s().-]/', '', $phone );
    if ( ! c360_consultation_valid_reference( $reference )
        || ! preg_match( '/^.{1,140}$/uD', $name ) || ! preg_match( '/^.{1,140}$/uD', $product )
        || strlen( $phone ) > 32 || ! preg_match( '/^(?:0|\+?84)(?:[35789][0-9]{8}|2[0-9]{9})$/D', $phone_digits )
        || ! preg_match( '/^.{0,2000}$/usD', $note )
        || ( $email !== '' && ( strlen( $email ) > 140 || ! is_email( $email ) ) ) ) {
        c360_consultation_result( 'invalid', c360_consultation_valid_reference( $reference ) ? $reference : '' );
    }

    $payload = wp_json_encode( array(
        'source_record_id' => $reference,
        'customer_name' => $name,
        'phone_number' => $phone,
        'email' => $email,
        'interested_product' => $product,
        'consultation_note' => $note,
        'marketing_consent' => ! empty( $_POST['marketing_consent'] ),
    ), JSON_UNESCAPED_UNICODE );
    if ( ! is_string( $payload ) ) {
        c360_consultation_result( 'invalid', $reference );
    }
    $timestamp = (string) time();
    $sig = base64_encode( hash_hmac( 'sha256', $timestamp . '.' . $payload, C360_CONSULTATION_SECRET, true ) );

    $headers = array(
        'Content-Type' => 'application/json',
        'X-C360-Timestamp' => $timestamp,
        'X-C360-Signature' => $sig,
    );
    if ( c360_consultation_is_local_url( C360_CONSULTATION_URL )
        && wp_parse_url( C360_CONSULTATION_URL, PHP_URL_HOST ) === '127.0.0.1' ) {
        $headers['Host'] = 'crm.localhost:8000';
    }
    $response = wp_safe_remote_post( C360_CONSULTATION_URL, array(
        'timeout' => 12,
        'redirection' => 0,
        'headers' => $headers,
        'body' => $payload,
    ) );
    if ( is_wp_error( $response ) ) {
        error_log( 'CV11 consultation: delivery error ' . $response->get_error_code() );
        c360_consultation_result( 'error', $reference );
    }
    $status = wp_remote_retrieve_response_code( $response );
    $body = json_decode( wp_remote_retrieve_body( $response ), true );
    $result = isset( $body['message']['status'] ) ? $body['message']['status'] : null;
    if ( 200 === $status && in_array( $result, array( 'created', 'replay' ), true ) ) {
        c360_consultation_result( 'success' );
    }
    if ( 200 === $status && 'needs_review' === $result ) {
        c360_consultation_result( 'review' );
    }
    error_log( 'CV11 consultation: CRM HTTP ' . intval( $status ) );
    c360_consultation_result( 'error', $reference );
}

// Allow only the configured local consultation endpoint.
function c360_consultation_is_local_url( $url ) {
    return defined( 'C360_CONSULTATION_URL' )
        && C360_CONSULTATION_URL === $url
        && in_array( $url, array(
            'http://127.0.0.1:8000/api/method/cellphones_c360.api.consultation.submit',
            'http://crm.localhost:8000/api/method/cellphones_c360.api.consultation.submit',
            'http://crm.localhost:8001/api/method/cellphones_c360.api.consultation.submit',
        ), true );
}
add_filter( 'http_request_host_is_external', function ( $external, $host, $url ) {
    return c360_consultation_is_local_url( $url ) || $external;
}, 10, 3 );
add_filter( 'http_allowed_safe_ports', function ( $ports, $host, $url ) {
    if ( c360_consultation_is_local_url( $url ) ) {
        $ports[] = wp_parse_url( $url, PHP_URL_PORT );
    }
    return $ports;
}, 10, 3 );
