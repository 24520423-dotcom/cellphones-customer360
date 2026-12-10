<?php

defined( 'ABSPATH' ) || exit;

add_action( 'admin_menu', function () {
    add_management_page( 'C360 Odoo', 'C360 Odoo', 'manage_options', 'c360-odoo-sync', 'c360_odoo_admin_page' );
} );

add_action( 'admin_post_c360_odoo_retry', function () {
    if ( ! current_user_can( 'manage_options' ) ) {
        wp_die( 'Forbidden', 'Forbidden', array( 'response' => 403 ) );
    }
    $id = absint( $_POST['job_id'] ?? 0 );
    check_admin_referer( 'c360_odoo_retry_' . $id );
    global $wpdb;
    $table = c360_odoo_queue_table();
    $now = gmdate( 'Y-m-d H:i:s' );
    $wpdb->query( $wpdb->prepare(
        "UPDATE $table SET status = 'pending', attempts = 0, revision = revision + 1, last_code = '',
         next_at = %s, updated_at = %s WHERE id = %d AND status IN ('failed','retry')",
        $now, $now, $id
    ) );
    wp_safe_redirect( admin_url( 'tools.php?page=c360-odoo-sync' ), 303 );
    exit;
} );

add_action( 'admin_post_c360_odoo_check_schema', function () {
    if ( ! current_user_can( 'manage_options' ) ) {
        wp_die( 'Forbidden', 'Forbidden', array( 'response' => 403 ) );
    }
    check_admin_referer( 'c360_odoo_check_schema' );
    try {
        $api = new C360_Odoo_API();
        $api->verify_order_schema( true );
        $api->verify_order_access();
        $result = 'schema_and_access_ok';
    } catch ( C360_Odoo_Sync_Error $error ) {
        $result = $error->reason;
    }
    wp_safe_redirect( add_query_arg( 'c360_check', rawurlencode( $result ), admin_url( 'tools.php?page=c360-odoo-sync' ) ), 303 );
    exit;
} );

function c360_odoo_admin_page() {
    global $wpdb;
    $table = c360_odoo_queue_table();
    $page = max( 1, absint( $_GET['c360_page'] ?? 1 ) );
    $jobs = $wpdb->get_results( $wpdb->prepare(
        "SELECT id,kind,reference,order_id,status,attempts,remote_id,last_code,next_at,updated_at
         FROM $table ORDER BY updated_at DESC, id DESC LIMIT 51 OFFSET %d",
        ( $page - 1 ) * 50
    ) ) ?: array();
    $url = admin_url( 'tools.php?page=c360-odoo-sync' );
    ?>
    <div class="wrap">
        <h1>C360 Odoo</h1>
        <p>Tư vấn: <?php echo c360_odoo_enabled( 'consultation' ) ? 'Bật' : 'Tắt'; ?> · Đơn hàng: <?php echo c360_odoo_enabled( 'orders' ) ? 'Bật' : 'Tắt'; ?></p>
        <form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>">
            <input type="hidden" name="action" value="c360_odoo_check_schema">
            <?php wp_nonce_field( 'c360_odoo_check_schema' ); ?>
            <button class="button" type="submit">Kiểm tra trường và quyền JSON-2</button>
        </form>
        <?php if ( isset( $_GET['c360_check'] ) && is_string( $_GET['c360_check'] ) ) : ?>
            <p role="status"><?php echo esc_html( wp_unslash( $_GET['c360_check'] ) ); ?></p>
        <?php endif; ?>
        <p>Thời gian UTC. Với tư vấn, <code>synced</code> là webhook Odoo đã trả lời; tìm Lead theo mã tham chiếu để đối soát.</p>
        <table class="widefat striped">
            <thead><tr><th>Luồng</th><th>Mã tham chiếu</th><th>Trạng thái</th><th>Số lần thử</th><th>ID Odoo</th><th>Mã lỗi</th><th>Cập nhật</th><th>Lần chạy tiếp</th><th>Thao tác</th></tr></thead>
            <tbody>
            <?php foreach ( array_slice( $jobs, 0, 50 ) as $job ) : ?>
                <tr>
                    <td><?php echo esc_html( $job->kind ); ?></td>
                    <td><?php echo esc_html( $job->reference ); ?></td>
                    <td><?php echo esc_html( $job->status ); ?></td>
                    <td><?php echo esc_html( $job->attempts ); ?></td>
                    <td><?php echo esc_html( $job->remote_id ?: '—' ); ?></td>
                    <td><?php echo esc_html( $job->last_code ); ?></td>
                    <td><?php echo esc_html( $job->updated_at ); ?></td>
                    <td><?php echo esc_html( in_array( $job->status, array( 'retry', 'pending' ), true ) ? $job->next_at : '—' ); ?></td>
                    <td>
                        <?php if ( in_array( $job->status, array( 'failed', 'retry' ), true ) ) : ?>
                            <form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>">
                                <input type="hidden" name="action" value="c360_odoo_retry">
                                <input type="hidden" name="job_id" value="<?php echo esc_attr( $job->id ); ?>">
                                <?php wp_nonce_field( 'c360_odoo_retry_' . $job->id ); ?>
                                <button class="button" type="submit">Thử lại</button>
                            </form>
                        <?php endif; ?>
                    </td>
                </tr>
            <?php endforeach; ?>
            </tbody>
        </table>
        <?php if ( $page > 1 ) : ?>
            <a href="<?php echo esc_url( add_query_arg( 'c360_page', $page - 1, $url ) ); ?>">Trang trước</a>
        <?php endif; ?>
        <?php if ( count( $jobs ) > 50 ) : ?>
            <a href="<?php echo esc_url( add_query_arg( 'c360_page', $page + 1, $url ) ); ?>">Trang sau</a>
        <?php endif; ?>
    </div>
    <?php
}
