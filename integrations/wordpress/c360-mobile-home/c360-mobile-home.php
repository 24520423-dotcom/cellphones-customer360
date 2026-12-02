<?php
/**
 * Plugin Name: C360 Mobile - Storefront Homepage
 * Description: C360 Mobile storefront for the existing Flatsome and WooCommerce catalog.
 * Version: 1.1.0
 * Author: CV11 Project
 * Text Domain: c360-mobile-home
 */

if (!defined('ABSPATH')) {
    exit;
}

/** Activate: save the old homepage and site identity; then create/switch to a NEW page. */
function c360_mobile_home_activate() {
    if (!class_exists('WooCommerce')) {
        wp_die(esc_html__('Please activate WooCommerce before activating C360 Mobile Homepage.', 'c360-mobile-home'));
    }

    $previous = array(
        'show_on_front'    => get_option('show_on_front'),
        'page_on_front'    => (int) get_option('page_on_front'),
        'blogname'         => get_option('blogname'),
        'blogdescription'  => get_option('blogdescription'),
    );
    update_option('c360_mobile_previous_home', $previous, false);

    $existing = get_page_by_path('c360-mobile', OBJECT, 'page');
    if ($existing && 'trash' !== $existing->post_status) {
        $page_id = (int) $existing->ID;
        if ('publish' !== $existing->post_status) {
            wp_update_post(array('ID' => $page_id, 'post_status' => 'publish'));
        }
    } else {
        $page_id = wp_insert_post(array(
            'post_title'   => 'C360 Mobile - Điện thoại & Công nghệ',
            'post_name'    => 'c360-mobile',
            'post_content' => '[c360_mobile_home]',
            'post_status'  => 'publish',
            'post_type'    => 'page',
            'post_author'  => get_current_user_id() ?: 1,
            'comment_status' => 'closed',
        ), true);
        if (is_wp_error($page_id) || !$page_id) {
            wp_die(esc_html__('Could not create the C360 Mobile homepage.', 'c360-mobile-home'));
        }
    }

    // Preserve the original homepage post; change only WordPress front-page options.
    update_option('c360_mobile_home_page_id', (int) $page_id, false);
    update_option('show_on_front', 'page');
    update_option('page_on_front', (int) $page_id);
    update_option('blogname', 'C360 Mobile');
    update_option('blogdescription', 'Điện thoại & Công nghệ');
}
register_activation_hook(__FILE__, 'c360_mobile_home_activate');

/** Deactivate: restore old front page and title (but do not delete the new page). */
function c360_mobile_home_deactivate() {
    $prev = get_option('c360_mobile_previous_home');
    if (!is_array($prev)) {
        return;
    }
    $our_page = (int) get_option('c360_mobile_home_page_id');
    if ('page' === get_option('show_on_front') && (int) get_option('page_on_front') === $our_page) {
        update_option('show_on_front', $prev['show_on_front']);
        update_option('page_on_front', (int) $prev['page_on_front']);
    }
    if ('C360 Mobile' === get_option('blogname')) {
        update_option('blogname', $prev['blogname']);
    }
    if ('Điện thoại & Công nghệ' === get_option('blogdescription')) {
        update_option('blogdescription', $prev['blogdescription']);
    }
}
register_deactivation_hook(__FILE__, 'c360_mobile_home_deactivate');


require_once __DIR__ . '/storefront.php';

function c360_mobile_home_shortcode() {
    if (!function_exists('wc_get_products')) {
        return '<p>WooCommerce cần được kích hoạt để hiển thị sản phẩm.</p>';
    }

    $shop_url = wc_get_page_permalink('shop');
    $brands = c360_mobile_brands();
    $featured = c360_mobile_products(['featured' => true, 'limit' => 8]);
    if (!$featured) {
        $featured = c360_mobile_products(['limit' => 8]);
    }
    $hero = null;
    foreach ($featured as $product) {
        if ($product->get_image_id()) {
            $hero = $product;
            break;
        }
    }
    $sale_ids = wc_get_product_ids_on_sale();
    $sale = $sale_ids ? c360_mobile_products(['include' => $sale_ids, 'limit' => 4]) : [];

    ob_start();
    ?>
    <div class="c360-mobile-home c360-width">
        <div class="c360-opening">
            <?php if ($brands) : ?>
                <nav class="c360-category-list" aria-label="Danh mục điện thoại">
                    <h2>Thương hiệu</h2>
                    <?php foreach ($brands as $brand) : ?>
                        <a href="<?php echo esc_url(c360_mobile_brand_url($brand)); ?>"><?php echo esc_html($brand->name); ?></a>
                    <?php endforeach; ?>
                    <a class="c360-all-brands" href="<?php echo esc_url($shop_url); ?>">Tất cả điện thoại</a>
                </nav>
            <?php endif; ?>

            <section class="c360-hero">
                <div class="c360-hero-copy">
                    <h1>Chọn điện thoại<br>hợp với bạn.</h1>
                    <p>So sánh mẫu máy, xem giá và nhận tư vấn từ C360 Mobile.</p>
                    <a class="c360-action c360-action-light" href="<?php echo esc_url($shop_url); ?>">Xem điện thoại</a>
                </div>
                <?php if ($hero) : ?>
                    <a class="c360-hero-image" href="<?php echo esc_url($hero->get_permalink()); ?>" aria-label="<?php echo esc_attr($hero->get_name()); ?>">
                        <?php echo wp_kses_post($hero->get_image('woocommerce_single', ['loading' => 'eager', 'fetchpriority' => 'high'])); ?>
                    </a>
                <?php endif; ?>
            </section>
        </div>

        <div class="c360-services" aria-label="Dịch vụ cửa hàng">
            <a href="<?php echo esc_url(c360_mobile_consultation_url()); ?>"><strong>Tư vấn chọn máy</strong><span>Gửi câu hỏi về sản phẩm</span></a>
            <a href="<?php echo esc_url(home_url('/#c360-giao-hang')); ?>"><strong>Giao hàng và COD</strong><span>Xem thông tin giao hàng</span></a>
            <?php if ($sale) : ?>
                <a href="#c360-uu-dai"><strong>Ưu đãi đang có</strong><span>Xem giá giảm trong danh mục</span></a>
            <?php else : ?>
                <a href="<?php echo esc_url(wc_get_page_permalink('myaccount')); ?>"><strong>Quản lý đơn hàng</strong><span>Xem lịch sử trong tài khoản</span></a>
            <?php endif; ?>
        </div>

        <?php c360_mobile_product_section('Điện thoại nổi bật', $featured, $shop_url); ?>
        <?php c360_mobile_product_section('Ưu đãi đang có', $sale, '', 'c360-uu-dai'); ?>

        <?php if ($brands) : ?>
            <div class="c360-section">
                <h2>Mua theo thương hiệu</h2>
                <nav class="c360-brand-strip" aria-label="Sản phẩm theo thương hiệu">
                    <?php foreach ($brands as $brand) : ?>
                        <a href="<?php echo esc_url(c360_mobile_brand_url($brand)); ?>"><?php echo esc_html($brand->name); ?></a>
                    <?php endforeach; ?>
                </nav>
            </div>
        <?php endif; ?>

        <section class="c360-home-consult c360-section">
            <div><h2>Cần tư vấn chọn điện thoại?</h2><p>Cho biết mẫu máy bạn quan tâm và câu hỏi của bạn.</p></div>
            <a class="c360-action" href="<?php echo esc_url(c360_mobile_consultation_url()); ?>">Đăng ký tư vấn</a>
        </section>
    </div>
    <?php
    return ob_get_clean();
}
add_shortcode('c360_mobile_home', 'c360_mobile_home_shortcode');
