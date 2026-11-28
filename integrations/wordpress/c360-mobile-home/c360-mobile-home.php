<?php
/**
 * Plugin Name: C360 Mobile - Storefront Homepage
 * Description: Reversible mobile-phone storefront homepage for the CV11 WooCommerce demo. Keeps existing theme, products, orders and integrations.
 * Version: 1.0.0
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

function c360_mobile_home_styles() {
    if (!is_front_page() && !is_page((int) get_option('c360_mobile_home_page_id'))) {
        return;
    }
    wp_register_style('c360-mobile-home', false, array(), '1.0.0');
    wp_enqueue_style('c360-mobile-home');
    $css = <<<'CSS'
.c360-mobile-home{--red:#d21d34;--ink:#1b2432;--muted:#697486;--line:#e8ebf0;--bg:#f5f6f9;color:var(--ink);font-family:Arial,Helvetica,sans-serif;line-height:1.5;max-width:1220px;margin:8px auto 44px;padding:0 12px;box-sizing:border-box}
.c360-mobile-home *{box-sizing:border-box}
.c360-mobile-home a{text-decoration:none!important;transition:transform .15s ease,box-shadow .15s ease,color .15s ease}
.c360-mobile-home .c360-top{display:flex;align-items:center;justify-content:space-between;gap:16px;background:#fff;border:1px solid var(--line);border-radius:16px;padding:12px 18px;margin-bottom:14px;flex-wrap:wrap}
.c360-mobile-home .c360-brand{font-weight:900;font-size:23px;letter-spacing:-.6px;color:var(--ink)}
.c360-mobile-home .c360-brand strong{color:var(--red)}
.c360-mobile-home .c360-search{display:flex;align-items:center;flex:1;min-width:230px;max-width:550px;background:var(--bg);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.c360-mobile-home .c360-search input{background:transparent!important;border:0!important;box-shadow:none!important;outline:none!important;font-size:14px!important;margin:0!important;padding:11px 13px!important;width:100%;height:43px!important}
.c360-mobile-home .c360-search button{border:0;cursor:pointer;background:var(--red);color:#fff;font-size:13px;font-weight:700;height:43px;padding:0 16px;white-space:nowrap}
.c360-mobile-home .c360-toplinks{display:flex;gap:12px;font-size:13px;font-weight:700}
.c360-mobile-home .c360-toplinks a{color:var(--ink)}
.c360-mobile-home .c360-hero{position:relative;overflow:hidden;display:grid;grid-template-columns:1.5fr .8fr;gap:28px;align-items:center;background:linear-gradient(115deg,#96162e,#ca233c 65%,#e04153);border-radius:22px;padding:48px 55px;color:#fff;min-height:315px}
.c360-mobile-home .c360-hero:before{content:"";position:absolute;inset:auto -60px -160px auto;width:460px;height:460px;border-radius:50%;border:75px solid rgba(255,255,255,.08)}
.c360-mobile-home .c360-eyebrow{font-size:12px!important;letter-spacing:2px;font-weight:800;color:#ffd6db;text-transform:uppercase;margin:0 0 12px!important}
.c360-mobile-home .c360-hero h1{font-size:clamp(30px,4vw,48px);font-weight:900;line-height:1.13;letter-spacing:-1.3px;color:#fff!important;margin:0 0 15px!important;max-width:650px}
.c360-mobile-home .c360-hero p{font-size:15px;color:#ffe9ec!important;max-width:520px;margin:0 0 25px!important}
.c360-mobile-home .c360-btn{display:inline-block!important;border-radius:11px!important;background:#fff!important;color:#9f1730!important;font-weight:800!important;font-size:14px!important;padding:13px 22px!important;box-shadow:0 8px 20px rgba(0,0,0,.09)}
.c360-mobile-home .c360-btn:hover{transform:translateY(-2px)}
.c360-mobile-home .c360-hero-art{height:220px;display:flex;align-items:center;justify-content:center;position:relative;z-index:1}
.c360-mobile-home .c360-art-phone{height:207px;width:106px;background:#111a2e;border:5px solid #242e41;border-radius:23px;padding:8px;box-shadow:22px 26px 27px rgba(0,0,0,.22);transform:rotate(13deg);position:relative}
.c360-mobile-home .c360-art-phone:after{content:"";position:absolute;width:36px;height:7px;border-radius:0 0 9px 9px;background:#111a2e;top:0;left:calc(50% - 18px)}
.c360-mobile-home .c360-art-screen{width:100%;height:100%;border-radius:12px;background:radial-gradient(circle at 15% 20%,#f5c0df,transparent 43%),linear-gradient(145deg,#e69fac,#7e9de9 50%,#1d2d6b);display:flex;align-items:end;justify-content:center;padding-bottom:18px;font-weight:900;color:rgba(255,255,255,.8);font-size:21px}
.c360-mobile-home .c360-art-phone.back{position:absolute;transform:translate(-80px,-7px) rotate(-17deg);background:#e5e8ec;border-color:#cad1d9;box-shadow:0 18px 24px rgba(0,0,0,.12)}
.c360-mobile-home .c360-art-phone.back .c360-art-screen{background:linear-gradient(135deg,#f1f4f7,#8ca7b8 60%,#bbc4d1)}
.c360-mobile-home .c360-section{margin:27px 0}
.c360-mobile-home .c360-heading{display:flex;align-items:baseline;justify-content:space-between;gap:16px;margin:0 0 15px}
.c360-mobile-home .c360-heading h2{font-size:23px!important;font-weight:900!important;letter-spacing:-.5px;margin:0!important;color:var(--ink)!important}
.c360-mobile-home .c360-heading a{font-size:13px;font-weight:800;color:var(--red)}
.c360-mobile-home .c360-brand-grid{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:11px}
.c360-mobile-home .c360-brand-item{background:#fff;border:1px solid var(--line);border-radius:13px;display:flex;align-items:center;justify-content:center;padding:17px 9px;color:var(--ink)!important;font-weight:800;font-size:16px;min-height:66px;box-shadow:0 3px 9px rgba(25,38,56,.03)}
.c360-mobile-home .c360-brand-item:hover{border-color:#f0a6b0;box-shadow:0 8px 15px rgba(26,38,58,.08);transform:translateY(-2px)}
.c360-mobile-home .c360-promos{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.c360-mobile-home .c360-promo{padding:21px 22px;background:#fff;border-radius:15px;border:1px solid var(--line);display:flex;align-items:center;gap:14px}
.c360-mobile-home .c360-promo-ico{width:39px;height:39px;flex-shrink:0;border-radius:11px;background:#fff0f2;color:var(--red);font-size:19px;display:flex;align-items:center;justify-content:center}
.c360-mobile-home .c360-promo strong{font-size:13px;color:var(--ink);display:block}
.c360-mobile-home .c360-promo span{font-size:12px;color:var(--muted);display:block;margin-top:3px}
.c360-mobile-home .c360-product-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}
.c360-mobile-home .c360-card{position:relative;background:#fff;border:1px solid var(--line);border-radius:16px;padding:15px;box-shadow:0 3px 13px rgba(28,37,53,.035);min-width:0;display:flex;flex-direction:column}
.c360-mobile-home .c360-card:hover{box-shadow:0 13px 25px rgba(28,37,53,.1);transform:translateY(-2px)}
.c360-mobile-home .c360-tag{position:absolute;top:13px;left:13px;z-index:1;font-size:10px;line-height:1.2;background:#d82339;color:#fff;border-radius:6px;padding:5px 8px;font-weight:800}
.c360-mobile-home .c360-product-image{height:180px;display:flex;align-items:center;justify-content:center;overflow:hidden;margin-bottom:13px;background:#f7f8fb;border-radius:11px}
.c360-mobile-home .c360-product-image img{width:100%;height:100%;object-fit:contain;padding:10px;margin:0}
.c360-mobile-home .c360-fallback{width:79px;height:148px;border:4px solid #1d283b;background:#d2dced;border-radius:17px;box-shadow:11px 15px 18px rgba(45,62,90,.18);display:flex;align-items:center;justify-content:center;position:relative}
.c360-mobile-home .c360-fallback:before{content:"";position:absolute;width:28px;height:5px;top:4px;border-radius:0 0 7px 7px;background:#20283a}
.c360-mobile-home .c360-fallback span{display:block;width:calc(100% - 9px);height:calc(100% - 10px);border-radius:12px;background:radial-gradient(circle at 30% 25%,#ecd8fc,transparent 52%),linear-gradient(135deg,#a8b7e3,#455d9a);color:rgba(255,255,255,.7);font-weight:900;font-size:11px;text-align:center;padding-top:60px}
.c360-mobile-home .c360-product-name{font-size:13px!important;line-height:1.45!important;font-weight:800!important;min-height:58px;display:block;color:var(--ink)!important;margin-bottom:7px}
.c360-mobile-home .c360-price{font-size:15px;font-weight:900;color:var(--red);min-height:37px;margin-top:auto;margin-bottom:9px}
.c360-mobile-home .c360-price del{font-size:11px;color:#8893a3;font-weight:500;display:block;opacity:1}
.c360-mobile-home .c360-price ins{text-decoration:none;font-weight:900}
.c360-mobile-home .c360-stock{font-size:11px;color:#2d865f;font-weight:700;margin-bottom:9px}
.c360-mobile-home .c360-stock.out{color:#b53b43}
.c360-mobile-home .c360-card-action{display:block;text-align:center;background:var(--red);color:#fff!important;padding:9px 10px;border-radius:9px;font-size:12px;font-weight:800}
.c360-mobile-home .c360-card-action:hover{background:#a9152b}
.c360-mobile-home .c360-consult{display:flex;align-items:center;justify-content:space-between;gap:20px;flex-wrap:wrap;padding:27px 30px;border:1px solid #f1d9dc;border-radius:18px;background:linear-gradient(110deg,#fff2f3,#fff)}
.c360-mobile-home .c360-consult h2{font-size:22px!important;color:var(--ink)!important;margin:0 0 7px!important}
.c360-mobile-home .c360-consult p{margin:0!important;font-size:14px;color:var(--muted)}
.c360-mobile-home .c360-consult a{background:var(--red);color:#fff!important;padding:12px 20px;border-radius:11px;font-weight:800;font-size:13px}
@media(max-width:850px){.c360-mobile-home .c360-brand-grid{grid-template-columns:repeat(3,1fr)}.c360-mobile-home .c360-product-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.c360-mobile-home .c360-promos{grid-template-columns:1fr}.c360-mobile-home .c360-hero{padding:30px;gap:10px}}
@media(max-width:575px){.c360-mobile-home{padding:0 5px}.c360-mobile-home .c360-top{padding:11px}.c360-mobile-home .c360-search{order:3;min-width:100%;max-width:none}.c360-mobile-home .c360-toplinks{font-size:12px}.c360-mobile-home .c360-brand{font-size:21px}.c360-mobile-home .c360-hero{grid-template-columns:1fr;padding:29px 24px;min-height:0}.c360-mobile-home .c360-hero-art{display:none}.c360-mobile-home .c360-hero h1{font-size:32px}.c360-mobile-home .c360-heading h2{font-size:19px!important}.c360-mobile-home .c360-brand-grid{grid-template-columns:repeat(3,1fr)}.c360-mobile-home .c360-brand-item{font-size:13px;padding:12px 4px;min-height:52px}.c360-mobile-home .c360-product-grid{gap:9px}.c360-mobile-home .c360-card{padding:10px}.c360-mobile-home .c360-product-image{height:148px}.c360-mobile-home .c360-product-name{font-size:12px!important}.c360-mobile-home .c360-consult{padding:22px}}
CSS;
    wp_add_inline_style('c360-mobile-home', $css);
}
add_action('wp_enqueue_scripts', 'c360_mobile_home_styles', 20);

function c360_mobile_brand_link($name, $fallback) {
    $term = get_term_by('name', $name, 'product_cat');
    if ($term && !is_wp_error($term)) {
        $url = get_term_link($term);
        if (!is_wp_error($url)) {
            return $url;
        }
    }
    return $fallback;
}

function c360_mobile_home_shortcode() {
    if (!function_exists('wc_get_products')) {
        return '<p>WooCommerce cần được kích hoạt để hiển thị sản phẩm.</p>';
    }

    $shop_id = wc_get_page_id('shop');
    $shop_url = $shop_id > 0 ? get_permalink($shop_id) : home_url('/?post_type=product');
    $home_url = home_url('/');
    $products = wc_get_products(array(
        'status' => 'publish',
        'limit' => 12,
        'orderby' => 'date',
        'order' => 'DESC',
    ));
    $brands = array('Apple', 'Samsung', 'Xiaomi', 'OPPO', 'vivo', 'realme');
    $consult_page = get_page_by_path('dang-ky-tu-van-san-pham', OBJECT, 'page');
    if (!$consult_page) {
        // Find the consultation form page even if the user chose a different slug.
        $possible_pages = get_posts(array('post_type' => 'page', 'post_status' => 'publish', 'numberposts' => 100));
        foreach ($possible_pages as $possible) {
            if (has_shortcode($possible->post_content, 'c360_consultation_form')) {
                $consult_page = $possible;
                break;
            }
        }
    }
    $consult_url = $consult_page ? get_permalink($consult_page) : $shop_url;

    ob_start();
    ?>
    <div class="c360-mobile-home">
        <div class="c360-top">
            <a class="c360-brand" href="<?php echo esc_url($home_url); ?>">C360 <strong>MOBILE</strong></a>
            <form class="c360-search" role="search" method="get" action="<?php echo esc_url($home_url); ?>">
                <input type="search" name="s" placeholder="Tìm iPhone, Samsung, Xiaomi..." aria-label="Tìm sản phẩm" required>
                <input type="hidden" name="post_type" value="product">
                <button type="submit">Tìm kiếm</button>
            </form>
            <div class="c360-toplinks"><a href="<?php echo esc_url($shop_url); ?>">Cửa hàng</a><a href="<?php echo esc_url(wc_get_cart_url()); ?>">Giỏ hàng</a></div>
        </div>

        <section class="c360-hero">
            <div>
                <p class="c360-eyebrow">C360 MOBILE / DEMO STORE</p>
                <h1>Điện thoại mới.<br>Trải nghiệm mới.</h1>
                <p>Khám phá 25 mẫu điện thoại từ Apple, Samsung, Xiaomi, OPPO, vivo và realme. Ưu đãi mô phỏng phục vụ đồ án CV11.</p>
                <a class="c360-btn" href="<?php echo esc_url($shop_url); ?>">Khám phá điện thoại</a>
            </div>
            <div class="c360-hero-art" aria-hidden="true"><div class="c360-art-phone back"><div class="c360-art-screen"></div></div><div class="c360-art-phone"><div class="c360-art-screen">C360</div></div></div>
        </section>

        <section class="c360-section">
            <div class="c360-heading"><h2>Chọn thương hiệu yêu thích</h2><a href="<?php echo esc_url($shop_url); ?>">Tất cả sản phẩm</a></div>
            <div class="c360-brand-grid">
                <?php foreach ($brands as $brand) : ?>
                    <a class="c360-brand-item" href="<?php echo esc_url(c360_mobile_brand_link($brand, $shop_url)); ?>"><?php echo esc_html($brand); ?></a>
                <?php endforeach; ?>
            </div>
        </section>

        <section class="c360-section"><div class="c360-promos">
            <div class="c360-promo"><div class="c360-promo-ico">✓</div><div><strong>25 sản phẩm demo</strong><span>Đủ SKU, giá và tồn kho để kiểm thử</span></div></div>
            <div class="c360-promo"><div class="c360-promo-ico">⚡</div><div><strong>Đặt hàng nhanh</strong><span>WooCommerce đồng bộ với CRM</span></div></div>
            <div class="c360-promo"><div class="c360-promo-ico">✦</div><div><strong>Tư vấn sản phẩm</strong><span>Gửi yêu cầu trực tiếp về CRM Lead</span></div></div>
        </div></section>

        <section class="c360-section">
            <div class="c360-heading"><h2>Điện thoại nổi bật</h2><a href="<?php echo esc_url($shop_url); ?>">Xem cả 25 mẫu</a></div>
            <div class="c360-product-grid">
                <?php foreach ($products as $product) :
                    $product_url = get_permalink($product->get_id());
                    $product_name = $product->get_name();
                ?>
                    <article class="c360-card">
                        <?php if ($product->is_on_sale()) : ?><span class="c360-tag">GIẢM GIÁ</span><?php endif; ?>
                        <a class="c360-product-image" href="<?php echo esc_url($product_url); ?>" aria-label="<?php echo esc_attr($product_name); ?>">
                            <?php if ($product->get_image_id()) : ?>
                                <?php echo wp_kses_post($product->get_image('woocommerce_thumbnail')); ?>
                            <?php else : ?>
                                <span class="c360-fallback" aria-label="Chưa có ảnh sản phẩm"><span>PHONE</span></span>
                            <?php endif; ?>
                        </a>
                        <a class="c360-product-name" href="<?php echo esc_url($product_url); ?>"><?php echo esc_html($product_name); ?></a>
                        <div class="c360-price"><?php echo wp_kses_post($product->get_price_html()); ?></div>
                        <div class="c360-stock<?php echo $product->is_in_stock() ? '' : ' out'; ?>"><?php echo $product->is_in_stock() ? '● Còn hàng' : '● Hết hàng'; ?></div>
                        <a class="c360-card-action" href="<?php echo esc_url($product_url); ?>">Xem sản phẩm</a>
                    </article>
                <?php endforeach; ?>
            </div>
        </section>

        <section class="c360-section c360-consult">
            <div><h2>Cần tư vấn chọn điện thoại?</h2><p>Để lại sản phẩm quan tâm và ghi chú, đội ngũ sẽ tiếp nhận yêu cầu qua CRM.</p></div>
            <a href="<?php echo esc_url($consult_url); ?>">Đăng ký tư vấn</a>
        </section>
    </div>
    <?php
    return ob_get_clean();
}
add_shortcode('c360_mobile_home', 'c360_mobile_home_shortcode');
