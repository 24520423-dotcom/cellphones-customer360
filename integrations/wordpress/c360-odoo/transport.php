<?php

defined( 'ABSPATH' ) || exit;

class C360_Odoo_Sync_Error extends RuntimeException {
    public bool $retry;
    public string $reason;

    public function __construct( string $reason, bool $retry = false ) {
        parent::__construct( $reason );
        $this->reason = $reason;
        $this->retry = $retry;
    }
}

function c360_odoo_origin() {
    $url = rtrim( (string) c360_odoo_setting( 'URL' ), '/' );
    if ( ! preg_match( '~^https://[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$~iD', $url ) ) {
        throw new C360_Odoo_Sync_Error( 'invalid_odoo_url' );
    }
    return $url;
}

function c360_odoo_post( $url, array $payload, array $headers, $operation ) {
    $body = wp_json_encode( $payload, JSON_UNESCAPED_UNICODE );
    if ( ! is_string( $body ) ) {
        throw new C360_Odoo_Sync_Error( 'invalid_json:' . $operation );
    }
    $response = wp_safe_remote_post( $url, array(
        'timeout' => 10,
        'redirection' => 0,
        'limit_response_size' => 2097152,
        'sslverify' => true,
        'headers' => $headers + array(
            'Content-Type' => 'application/json; charset=utf-8',
            'Accept' => 'application/json',
        ),
        'body' => $body,
    ) );
    if ( is_wp_error( $response ) ) {
        throw new C360_Odoo_Sync_Error( 'transport:' . $operation, true );
    }
    $status = (int) wp_remote_retrieve_response_code( $response );
    $result = json_decode( wp_remote_retrieve_body( $response ), true );
    if ( 200 !== $status ) {
        $fault = is_array( $result ) ? ( $result['name'] ?? '' ) : '';
        $permanent = in_array( $fault, array(
            'odoo.exceptions.AccessError', 'odoo.exceptions.AccessDenied',
            'odoo.exceptions.UserError', 'odoo.exceptions.ValidationError',
            'builtins.TypeError', 'builtins.ValueError',
        ), true );
        $retry = ! $permanent && ( in_array( $status, array( 408, 425, 429 ), true ) || $status >= 500 );
        throw new C360_Odoo_Sync_Error( 'http_' . $status . ':' . $operation, $retry );
    }
    if ( JSON_ERROR_NONE !== json_last_error() ) {
        throw new C360_Odoo_Sync_Error( 'invalid_response:' . $operation, true );
    }
    return $result;
}

function c360_odoo_webhook_url() {
    $origin = c360_odoo_origin();
    $url = (string) c360_odoo_setting( 'WEBHOOK_URL' );
    if ( ! preg_match( '~^' . preg_quote( $origin, '~' ) . '/web/hook/[a-f0-9-]{36}$~iD', $url ) ) {
        throw new C360_Odoo_Sync_Error( 'invalid_webhook_url' );
    }
    return $url;
}

function c360_odoo_send_consultation( $payload ) {
    $result = c360_odoo_post( c360_odoo_webhook_url(), $payload, array(), 'consultation' );
    if ( ! is_array( $result ) || 'ok' !== ( $result['status'] ?? '' ) ) {
        throw new C360_Odoo_Sync_Error( 'invalid_acknowledgement:consultation', true );
    }
    return 0;
}

class C360_Odoo_API {
    private string $origin;
    private array $headers;
    private string $schema_cache;
    public int $company;

    public function __construct() {
        $this->origin = c360_odoo_origin();
        $key = (string) c360_odoo_setting( 'API_KEY' );
        $database = (string) c360_odoo_setting( 'DATABASE' );
        $this->company = (int) c360_odoo_setting( 'COMPANY_ID' );
        if ( ! preg_match( '/^[a-z0-9_-]+$/iD', $key ) || ( $database && ! preg_match( '/^[a-z0-9_.-]+$/iD', $database ) )
            || $this->company < 1 || (int) c360_odoo_setting( 'PRICELIST_ID' ) < 1
            || ! preg_match( '/^[a-z0-9][a-z0-9_-]{0,31}$/D', (string) c360_odoo_setting( 'STORE_ID' ) ) ) {
            throw new C360_Odoo_Sync_Error( 'invalid_orders_configuration' );
        }
        $this->headers = array( 'Authorization' => 'bearer ' . $key );
        if ( $database ) {
            $this->headers['X-Odoo-Database'] = $database;
        }
        $this->schema_cache = 'c360_odoo_schema_' . hash( 'sha256', "$this->origin:$database:$this->company:$key" );
    }

    public function call( $model, $method, $args ) {
        $args['context'] = ( $args['context'] ?? array() ) + array( 'allowed_company_ids' => array( $this->company ) );
        return c360_odoo_post( "$this->origin/json/2/$model/$method", $args, $this->headers, "$model/$method" );
    }

    public function search( $model, $domain, $fields, $limit, $context = array() ) {
        $result = $this->call( $model, 'search_read', array(
            'domain' => $domain, 'fields' => $fields, 'limit' => $limit, 'order' => 'id', 'context' => $context,
        ) );
        if ( ! is_array( $result ) || array_values( $result ) !== $result ) {
            throw new C360_Odoo_Sync_Error( 'invalid_search_response:' . $model, true );
        }
        return $result;
    }

    public function create( $model, $values ) {
        $ids = $this->call( $model, 'create', array( 'vals_list' => array( $values ) ) );
        if ( ! is_array( $ids ) || count( $ids ) !== 1 || ! is_int( $ids[0] ?? null ) || $ids[0] < 1 ) {
            throw new C360_Odoo_Sync_Error( 'invalid_create_response:' . $model, true );
        }
        return $ids[0];
    }

    public function verify_order_schema( $refresh = false ) {
        $fields = array(
            'res.partner' => array( 'name', 'email', 'phone', 'active', 'street', 'street2', 'city', 'zip', 'country_id' ),
            'res.country' => array( 'code' ),
            'product.product' => array( 'default_code', 'active', 'sale_ok', 'company_id', 'type' ),
            'product.pricelist' => array( 'currency_id', 'company_id', 'active' ),
            'res.currency' => array( 'name', 'rounding' ),
            'sale.order' => array(
                'partner_id', 'order_line', 'client_order_ref', 'origin', 'company_id', 'pricelist_id', 'currency_id', 'amount_total', 'state',
                'x_studio_khoa_ong_bo_on_hang', 'x_studio_tong_woocommerce', 'x_studio_giam_gia_woocommerce', 'x_studio_dau_vet_oi_chieu_on',
                'x_studio_ma_cong_thanh_toan', 'x_studio_ten_cong_thanh_toan', 'x_studio_woocommerce_a_ghi_nhan_thu_tien', 'x_studio_thoi_iem_woocommerce_ghi_nhan_thu_tien',
                'x_studio_trang_thai_woocommerce',
            ),
            'sale.order.line' => array( 'order_id', 'product_id', 'name', 'product_uom_qty', 'price_unit', 'discount', 'tax_ids', 'price_subtotal', 'price_total' ),
        );
        $types = array(
            'sale.order' => array(
                'order_line' => 'one2many:sale.order.line',
                'partner_id' => 'many2one:res.partner',
                'x_studio_khoa_ong_bo_on_hang' => 'char',
                'x_studio_tong_woocommerce' => 'float',
                'x_studio_giam_gia_woocommerce' => 'float',
                'x_studio_dau_vet_oi_chieu_on' => 'char',
                'x_studio_ma_cong_thanh_toan' => 'char',
                'x_studio_ten_cong_thanh_toan' => 'char',
                'x_studio_woocommerce_a_ghi_nhan_thu_tien' => 'boolean',
                'x_studio_thoi_iem_woocommerce_ghi_nhan_thu_tien' => 'datetime',
                'x_studio_trang_thai_woocommerce' => 'char',
            ),
            'sale.order.line' => array( 'product_id' => 'many2one:product.product', 'tax_ids' => 'many2many:account.tax' ),
        );
        $cached = get_transient( $this->schema_cache );
        $signature = hash( 'sha256', wp_json_encode( array( $fields, $types ) ) );
        if ( ! $refresh && $signature === $cached ) {
            return;
        }
        foreach ( $fields as $model => $required ) {
            $schema = $this->call( $model, 'fields_get', array( 'allfields' => $required, 'attributes' => array( 'type', 'relation' ) ) );
            foreach ( $required as $field ) {
                if ( empty( $schema[ $field ]['type'] ) ) {
                    throw new C360_Odoo_Sync_Error( "missing_field:$model.$field" );
                }
                $expected_type = $types[ $model ][ $field ] ?? null;
                $actual_type = $schema[ $field ]['type'] . ( empty( $schema[ $field ]['relation'] ) ? '' : ':' . $schema[ $field ]['relation'] );
                if ( $expected_type && $expected_type !== $actual_type ) {
                    throw new C360_Odoo_Sync_Error( "wrong_field_type:$model.$field" );
                }
            }
        }
        set_transient( $this->schema_cache, $signature, 15 * MINUTE_IN_SECONDS );
    }

    public function verify_order_access() {
        $permissions = array(
            'res.partner' => array( 'read', 'create' ),
            'res.country' => array( 'read' ),
            'product.product' => array( 'read' ),
            'product.pricelist' => array( 'read' ),
            'res.currency' => array( 'read' ),
            'sale.order' => array( 'read', 'create', 'write' ),
            'sale.order.line' => array( 'read', 'create' ),
        );
        foreach ( $permissions as $model => $operations ) {
            foreach ( $operations as $operation ) {
                if ( true !== $this->call( $model, 'has_access', array( 'operation' => $operation ) ) ) {
                    throw new C360_Odoo_Sync_Error( "missing_model_access:$model/$operation" );
                }
            }
        }
    }
}
