<?php
// Exercises the payment callbacks without booting WordPress.
define('ABSPATH', __DIR__);
define('C360_WOOCOMMERCE_WEBHOOK_URL', 'https://qa.example.test/webhook');

$hooks = [];
$can_edit = true;
$order = null;

function add_action($name, $callback) {
    global $hooks;
    $hooks[$name] = $callback;
}

function add_filter($name, $callback) {
    add_action($name, $callback);
}

function current_user_can($capability, $id) {
    return $GLOBALS['can_edit'] && $capability === 'edit_shop_order' && $id === 1;
}

function wc_get_order($id) {
    return $GLOBALS['order'];
}

function wc_get_webhook($id) {
    return new class {
        public function get_topic() { return 'order.updated'; }
        public function get_delivery_url() { return C360_WOOCOMMERCE_WEBHOOK_URL; }
    };
}

class WC_Order {
    public $method = 'cod';
    public $total = '100000';
    public $confirmed = '';
    public $writes = 0;
    public $status = 'processing';
    public $transaction = '';

    public function get_meta($key) { return $this->confirmed; }
    public function update_meta_data($key, $value) { $this->confirmed = $value; }
    public function get_id() { return 1; }
    public function save() { $this->writes++; }
    public function get_payment_method() { return $this->method; }
    public function get_total() { return $this->total; }
    public function get_date_paid() { return '2026-12-05T09:00:00'; }
    public function get_transaction_id() { return $this->transaction; }
    public function has_status($statuses) { return in_array($this->status, $statuses, true); }
}

require __DIR__ . '/../integrations/wordpress/c360-woocommerce/c360-woocommerce.php';

function check($condition, $label) {
    if (!$condition) {
        fwrite(STDERR, 'FAIL ' . $label . PHP_EOL);
        exit(1);
    }
    echo 'PASS ' . $label . PHP_EOL;
}

function confirmed_payload() {
    return $GLOBALS['hooks']['woocommerce_webhook_payload'](['id' => 1], 'order', 1, 2)['c360_payment_confirmed'];
}

$order = new WC_Order();
$order->transaction = 'qa-transaction';
check(confirmed_payload() === false, 'COD date_paid and transaction ID do not prove collection');
$hooks['woocommerce_payment_complete'](1);
check($order->writes === 0, 'Generic payment_complete does not confirm COD');
$can_edit = false;
$hooks['woocommerce_order_action_c360_confirm_cod']($order);
check($order->writes === 0, 'COD collection requires edit_shop_order');
$can_edit = true;
$hooks['woocommerce_order_action_c360_confirm_cod']($order);
$hooks['woocommerce_order_action_c360_confirm_cod']($order);
check($order->writes === 1 && confirmed_payload() === true, 'Authorized COD collection confirms once');
$order = new WC_Order();
$order->total = '0';
$hooks['woocommerce_order_action_c360_confirm_cod']($order);
check(!isset($hooks['woocommerce_order_actions']([], $order)['c360_confirm_cod']) && !confirmed_payload(), 'Zero-total COD is not recorded as collected');
$order = new WC_Order();
$order->method = 'bacs';
check(confirmed_payload() === false, 'Direct transfer date_paid alone is not proof');
$order->transaction = 'qa-bank-confirmation';
check(confirmed_payload() === true, 'Non-COD date and transaction proof are accepted');
