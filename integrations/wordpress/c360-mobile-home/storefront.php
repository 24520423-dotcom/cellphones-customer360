<?php

defined('ABSPATH') || exit;

add_filter('body_class', function ($classes) {
    if (class_exists('WooCommerce') && get_template() === 'flatsome') {
        $classes[] = 'c360-storefront';
    }
    return $classes;
});

add_action('wp_enqueue_scripts', function () {
    if (class_exists('WooCommerce')) {
        wp_enqueue_style('c360-mobile-storefront', plugins_url('storefront.css', __FILE__), [], '1.1.0');
        wp_enqueue_script('wc-cart-fragments');
    }
}, 30);

// Use Flatsome's WooCommerce archive template in place of the old shop landing content.
add_filter('theme_mod_html_shop_page_content', '__return_empty_string');

function c360_mobile_brands() {
    static $terms;
    if ($terms === null) {
        $phones = get_term_by('slug', 'dien-thoai', 'product_cat');
        $terms = $phones ? get_terms(['taxonomy' => 'product_cat', 'parent' => $phones->term_id]) : [];
        if (is_wp_error($terms)) {
            $terms = [];
        }
    }
    return $terms;
}

function c360_mobile_brand_url($brand) {
    return add_query_arg('c360_brand', $brand->slug, wc_get_page_permalink('shop'));
}

function c360_mobile_consultation_url() {
    $page = get_page_by_path('dang-ky-tu-van-san-pham');
    if ($page && $page->post_status === 'publish' && shortcode_exists('c360_consultation_form')) {
        return get_permalink($page);
    }
    return home_url('/#c360-ho-tro');
}

function c360_mobile_messenger_url() {
    $url = defined('C360_MESSENGER_URL') ? C360_MESSENGER_URL : 'https://m.me/1287737994416310';
    return preg_match('~^https://m\.me/[a-zA-Z0-9.]+/?$~D', $url) ? $url : '';
}

function c360_mobile_cart_link() {
    $count = WC()->cart ? WC()->cart->get_cart_contents_count() : 0;
    return sprintf(
        '<a class="c360-header-cart" href="%s">Giỏ hàng <span class="c360-cart-count">%d</span></a>',
        esc_url(wc_get_cart_url()),
        $count
    );
}

add_filter('woocommerce_add_to_cart_fragments', function ($fragments) {
    $fragments['a.c360-header-cart'] = c360_mobile_cart_link();
    return $fragments;
});

add_action('flatsome_after_header', function () {
    if (!class_exists('WooCommerce')) {
        return;
    }
    $tracking = get_page_by_path('track-order');
    $tracking_url = $tracking && $tracking->post_status === 'publish'
        && has_shortcode($tracking->post_content, 'woocommerce_order_tracking') ? get_permalink($tracking) : '';
    ?>
    <header class="c360-site-header">
        <div class="c360-header-inner c360-width">
            <a class="c360-logo" href="<?php echo esc_url(home_url('/')); ?>"><strong>C360</strong> Mobile</a>
            <a class="c360-catalog-link" href="<?php echo esc_url(wc_get_page_permalink('shop')); ?>">Danh mục</a>
            <form class="c360-header-search" role="search" method="get" action="<?php echo esc_url(home_url('/')); ?>">
                <input type="search" name="s" value="<?php echo esc_attr(get_search_query(false)); ?>" placeholder="Tìm điện thoại…" aria-label="Tìm điện thoại" required>
                <input type="hidden" name="post_type" value="product">
                <button type="submit">Tìm</button>
            </form>
            <nav class="c360-header-links" aria-label="Tài khoản và hỗ trợ">
                <a href="<?php echo esc_url(c360_mobile_consultation_url()); ?>">Tư vấn</a>
                <?php if ($tracking_url) : ?><a href="<?php echo esc_url($tracking_url); ?>">Tra cứu đơn</a><?php endif; ?>
                <a href="<?php echo esc_url(wc_get_page_permalink('myaccount')); ?>">Tài khoản</a>
                <?php echo wp_kses_post(c360_mobile_cart_link()); ?>
            </nav>
        </div>
    </header>
    <?php
}, 0);

add_action('flatsome_footer', function () {
    if (!class_exists('WooCommerce')) {
        return;
    }
    $messenger = c360_mobile_messenger_url();
    $form = c360_mobile_consultation_url();
    ?>
    <div class="c360-site-footer">
        <div class="c360-width c360-footer-grid">
            <div>
                <a class="c360-logo" href="<?php echo esc_url(home_url('/')); ?>"><strong>C360</strong> Mobile</a>
                <p>Cửa hàng mô phỏng phục vụ đồ án Customer 360. Các chính sách bên cạnh áp dụng cho quy trình mô phỏng.</p>
            </div>
            <div>
                <h2>Thông tin mua hàng</h2>
                <section id="c360-mua-hang"><h3>Đặt hàng</h3><p>Kiểm tra sản phẩm, số tiền và thông tin nhận hàng trước khi xác nhận đơn.</p></section>
                <section id="c360-bao-hanh"><h3>Bảo hành</h3><p>Gửi mã đơn và thông tin sản phẩm qua kênh hỗ trợ để tra cứu quy trình bảo hành mô phỏng.</p></section>
                <section id="c360-giao-hang"><h3>Giao hàng</h3><p>Phương thức giao hàng và phí áp dụng hiển thị ở bước thanh toán theo địa chỉ đã nhập.</p></section>
            </div>
            <div id="c360-ho-tro">
                <h2>Hỗ trợ</h2>
                <?php if ($form !== home_url('/#c360-ho-tro')) : ?><a href="<?php echo esc_url($form); ?>">Gửi yêu cầu tư vấn</a><?php endif; ?>
                <?php if ($messenger) : ?>
                    <a class="c360-action" href="<?php echo esc_url($messenger); ?>" target="_blank" rel="noopener noreferrer">Chat qua Messenger</a>
                    <a href="https://www.facebook.com/1287737994416310" target="_blank" rel="noopener noreferrer">Fanpage C360 Mobile</a>
                <?php endif; ?>
            </div>
        </div>
    </div>
    <?php
}, 1);

function c360_mobile_products($args) {
    return wc_get_products(array_merge([
        'status' => 'publish',
        'visibility' => 'catalog',
        'orderby' => 'date',
        'order' => 'DESC',
        'type' => ['simple', 'variable', 'grouped', 'external'],
    ], $args));
}

function c360_mobile_discount($product) {
    if (!$product->is_type('simple') || !$product->is_on_sale()) {
        return 0;
    }
    $regular = (float) $product->get_regular_price();
    $current = (float) $product->get_price();
    return $regular > $current ? (int) floor(100 * ($regular - $current) / $regular) : 0;
}

function c360_mobile_specs($product) {
    $specs = [];
    foreach ($product->get_attributes() as $key => $attribute) {
        if (!$attribute->get_visible()) {
            continue;
        }
        $value = $product->get_attribute($key);
        if ($value !== '') {
            $specs[] = $value;
        }
        if (count($specs) === 2) {
            break;
        }
    }
    return implode(' · ', $specs);
}

function c360_mobile_product_section($title, $products, $more_url = '', $section_id = '') {
    if (!$products) {
        return;
    }
    ?>
    <section class="c360-section"<?php if ($section_id) : ?> id="<?php echo esc_attr($section_id); ?>"<?php endif; ?>>
        <div class="c360-heading">
            <h2><?php echo esc_html($title); ?></h2>
            <?php if ($more_url) : ?><a href="<?php echo esc_url($more_url); ?>">Xem tất cả</a><?php endif; ?>
        </div>
        <div class="c360-product-grid">
            <?php foreach ($products as $product) :
                $url = $product->get_permalink();
                $discount = c360_mobile_discount($product);
                $specs = c360_mobile_specs($product);
                ?>
                <article class="c360-card">
                    <?php if ($discount) : ?><span class="c360-discount">−<?php echo esc_html($discount); ?>%</span><?php endif; ?>
                    <a class="c360-product-image" href="<?php echo esc_url($url); ?>" aria-label="<?php echo esc_attr($product->get_name()); ?>">
                        <?php echo wp_kses_post($product->get_image('woocommerce_thumbnail')); ?>
                    </a>
                    <h3><a href="<?php echo esc_url($url); ?>"><?php echo esc_html($product->get_name()); ?></a></h3>
                    <?php if ($specs) : ?><p class="c360-specs"><?php echo esc_html($specs); ?></p><?php endif; ?>
                    <div class="c360-price"><?php echo wp_kses_post($product->get_price_html()); ?></div>
                    <p class="c360-stock"><?php echo esc_html([
                        'instock' => 'Còn hàng', 'outofstock' => 'Hết hàng', 'onbackorder' => 'Có thể đặt trước',
                    ][$product->get_stock_status()] ?? ''); ?></p>
                    <a class="c360-action" href="<?php echo esc_url($url); ?>">Xem chi tiết</a>
                </article>
            <?php endforeach; ?>
        </div>
    </section>
    <?php
}

function c360_mobile_filter_value($key) {
    return isset($_GET[$key]) && is_string($_GET[$key]) ? sanitize_text_field(wp_unslash($_GET[$key])) : '';
}

add_action('woocommerce_product_query', function ($query) {
    $slug = c360_mobile_filter_value('c360_brand');
    foreach (c360_mobile_brands() as $brand) {
        if ($slug === $brand->slug) {
            $tax_query = $query->get('tax_query') ?: [];
            $tax_query[] = ['taxonomy' => 'product_cat', 'field' => 'term_id', 'terms' => [$brand->term_id]];
            $query->set('tax_query', $tax_query);
            break;
        }
    }
});

add_action('woocommerce_before_shop_loop', 'c360_mobile_catalog_filters', 5);
add_action('woocommerce_no_products_found', 'c360_mobile_catalog_filters', 5);
function c360_mobile_catalog_filters() {
    $brand = c360_mobile_filter_value('c360_brand');
    // WooCommerce treats an empty max_price as zero. Fixed ranges always supply valid values.
    $ranges = [
        '0,999999999999' => 'Mọi mức giá',
        '0,4999999' => 'Dưới 5 triệu',
        '5000000,9999999' => '5 đến dưới 10 triệu',
        '10000000,19999999' => '10 đến dưới 20 triệu',
        '20000000,999999999999' => 'Từ 20 triệu',
    ];
    $prices = c360_mobile_filter_value('min_price') . ',' . c360_mobile_filter_value('max_price');
    ?>
    <form class="c360-filters" method="get" action="<?php echo esc_url(wc_get_page_permalink('shop')); ?>">
        <label>Tìm trong cửa hàng<input type="search" name="s" value="<?php echo esc_attr(get_search_query(false)); ?>" placeholder="Tên sản phẩm"></label>
        <input type="hidden" name="post_type" value="product">
        <label>Thương hiệu<select name="c360_brand">
            <option value="">Tất cả</option>
            <?php foreach (c360_mobile_brands() as $term) : ?>
                <option value="<?php echo esc_attr($term->slug); ?>" <?php selected($brand, $term->slug); ?>><?php echo esc_html($term->name); ?></option>
            <?php endforeach; ?>
        </select></label>
        <label>Khoảng giá<select name="c360_price">
            <?php foreach ($ranges as $value => $label) : ?>
                <option value="<?php echo esc_attr($value); ?>" <?php selected($prices, $value); ?>><?php echo esc_html($label); ?></option>
            <?php endforeach; ?>
        </select></label>
        <?php $orderby = c360_mobile_filter_value('orderby'); ?>
        <?php if ($orderby !== '') : ?><input type="hidden" name="orderby" value="<?php echo esc_attr($orderby); ?>"><?php endif; ?>
        <button class="c360-action" type="submit">Áp dụng</button>
    </form>
    <?php
}

add_action('pre_get_posts', function ($query) {
    if (is_admin() || !$query->is_main_query() || !function_exists('wc_get_page_id')) {
        return;
    }
    $range = c360_mobile_filter_value('c360_price');
    if (!preg_match('/^([0-9]{1,12}),([0-9]{1,12})$/D', $range, $matches) || (float) $matches[1] > (float) $matches[2]) {
        return;
    }
    if ($query->is_post_type_archive('product') || $query->get('post_type') === 'product'
        || $query->is_page(wc_get_page_id('shop'))) {
        $_GET['min_price'] = $matches[1];
        $_GET['max_price'] = $matches[2];
    }
}, 5);

add_action('woocommerce_before_shop_loop_item_title', function () {
    global $product;
    if ($product instanceof WC_Product && ($discount = c360_mobile_discount($product))) {
        printf('<span class="c360-loop-discount">−%d%%</span>', $discount);
    }
}, 20);

add_action('woocommerce_after_shop_loop_item_title', function () {
    global $product;
    if ($product instanceof WC_Product && ($specs = c360_mobile_specs($product))) {
        printf('<div class="c360-specs">%s</div>', esc_html($specs));
    }
}, 30);

add_action('woocommerce_single_product_summary', function () {
    global $product;
    if (!$product instanceof WC_Product || !shortcode_exists('c360_consultation_form')) {
        return;
    }
    ?>
    <details class="c360-product-consult" <?php if (isset($_GET['c360_form'])) : ?>open<?php endif; ?>>
        <summary>Yêu cầu tư vấn về sản phẩm</summary>
        <?php echo do_shortcode('[c360_consultation_form product_id="' . $product->get_id() . '"]'); ?>
    </details>
    <?php
}, 35);
