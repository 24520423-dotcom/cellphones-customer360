<?php
// C360 Mobile text repair. Preview by default; explicit apply with backup.
// Run from PHP CLI, never place this script under htdocs.
if (PHP_SAPI !== 'cli') { http_response_code(403); exit; }
function c360_cp($n) { return json_decode(sprintf('"\\u%04x"', $n)); }
function c360_repair_candidate($s) {
    static $map = null;
    if ($map === null) {
        $map = [];
        for ($i = 128; $i < 256; $i++) $map[c360_cp($i)] = $i;
        $extra = [128=>0x20ac,130=>0x201a,131=>0x0192,132=>0x201e,133=>0x2026,134=>0x2020,135=>0x2021,136=>0x02c6,137=>0x2030,138=>0x0160,139=>0x2039,140=>0x0152,142=>0x017d,145=>0x2018,146=>0x2019,147=>0x201c,148=>0x201d,149=>0x2022,150=>0x2013,151=>0x2014,152=>0x02dc,153=>0x2122,154=>0x0161,155=>0x203a,156=>0x0153,158=>0x017e,159=>0x0178];
        foreach ($extra as $byte=>$cp) $map[c360_cp($cp)] = $byte;
    }
    if (!is_string($s) || !preg_match('//u', $s)) return $s;
    $a = preg_split('//u', $s, -1, PREG_SPLIT_NO_EMPTY);
    $out = ''; $n = count($a);
    for ($i=0; $i<$n; $i++) {
        $b = $map[$a[$i]] ?? 0;
        $len = ($b>=194 && $b<=223) ? 2 : (($b>=224 && $b<=239) ? 3 : (($b>=240 && $b<=244) ? 4 : 0));
        if ($len && $i+$len <= $n) {
            $raw = chr($b); $ok = true;
            for ($j=1; $j<$len; $j++) {
                $x = $map[$a[$i+$j]] ?? 0;
                if ($x<128 || $x>191) { $ok=false; break; }
                $raw .= chr($x);
            }
            // Limit proposed edits to common Latin/Vietnamese characters and punctuation/symbols.
            if ($ok && preg_match('/^[\p{Latin}\p{P}\p{S}\x{00a0}\x{0300}-\x{036f}]$/u', $raw)) {
                $out .= $raw; $i += $len-1; continue;
            }
        }
        $out .= $a[$i];
    }
    return $out;
}
function c360_is_serialized_like($s) { return preg_match('/^\s*(?:[aOsibdCrRE]:\d|N;)/', $s) === 1; }
function stop_c360($message) { fwrite(STDERR, $message."\n"); exit(1); }
if (in_array('--self-test', $argv, true)) {
    $pairs = ['Trang chá»§'=>'Trang chủ', "Ä\u{0090}iá»‡n thoáº¡i"=>'Điện thoại', 'CÃ´ng nghá»‡'=>'Công nghệ', 'Xanh LÃ¡'=>'Xanh Lá', 'Điện thoại mới. Apple Samsung'=>'Điện thoại mới. Apple Samsung'];
    foreach ($pairs as $before=>$after) {
        if (c360_repair_candidate($before)!==$after || c360_repair_candidate($after)!==$after) stop_c360('SELF TEST FAILED');
    }
    echo "SELF TEST OK\n"; exit(0);
}
$args = getopt('', ['wordpress:', 'preview', 'apply', 'prepare', 'backup:', 'expect:']);
$apply = array_key_exists('apply', $args);
$prepare = array_key_exists('prepare', $args);
$backup = $args['backup'] ?? null;
$expected = filter_var($args['expect'] ?? null, FILTER_VALIDATE_INT);
$root = isset($args['wordpress']) ? realpath($args['wordpress']) : false;
if (!$root || !is_file($root . '/wp-load.php') || count(array_intersect(['preview', 'apply', 'prepare'], array_keys($args))) > 1
    || ($apply && ($expected === false || $expected < 0))) {
    stop_c360('Use --wordpress=<path> with --preview, --prepare --backup=<path>, or --apply --backup=<path> --expect=<count>.');
}
if ($apply || $prepare) {
    if (!$backup || !is_file($backup) || filesize($backup) < 1024) stop_c360('A nonempty SQL backup file is required.');
    $real = realpath($backup);
    if (!$real || strpos(str_replace('\\', '/', $real), str_replace('\\', '/', $root) . '/') === 0) stop_c360('Keep the backup outside WordPress.');
    $handle = fopen($real, 'rb');
    if (!$handle) stop_c360('Cannot open backup.');
    $header = fread($handle, 8192); fclose($handle);
    if (!preg_match('/Database:\s*c360_shopdongho\b/i', $header)) stop_c360('Backup header does not identify c360_shopdongho.');
    echo "Backup header verified.\n";
}
define('SHORTINIT', true);
require $root.'/wp-load.php';
if (!defined('DB_NAME') || DB_NAME !== 'c360_shopdongho' || !isset($wpdb)) stop_c360('Wrong database or WordPress bootstrap failed.');
$wpdb->hide_errors();
$wpdb->set_charset($wpdb->dbh, 'utf8mb4', 'utf8mb4_unicode_ci');
if ($wpdb->get_var('SELECT DATABASE()') !== 'c360_shopdongho') stop_c360('Wrong active database.');
$checkout_options = [
    'woocommerce_cod_settings' => ['enabled','title','description','instructions','enable_for_methods','enable_for_virtual'],
    'woocommerce_flat_rate_1_settings' => ['title','tax_status','cost'],
    'woocommerce_free_shipping_2_settings' => ['title','requires','min_amount','ignore_discounts'],
];
$sets = [
 ['Site title/tagline',$wpdb->options,'option_id',"option_name IN ('blogname','blogdescription')",['option_value']],
 ['Page/menu/product/media titles',$wpdb->posts,'ID',"post_type IN ('page','post','product','product_variation','nav_menu_item','attachment','wp_block','wp_navigation','blocks','ux_template')",['post_title']],
 ['Page/product descriptions',$wpdb->posts,'ID',"post_type IN ('page','post','product','product_variation','attachment','wp_block','wp_navigation','blocks','ux_template')",['post_content','post_excerpt']],
 ['Category/brand/tag names',$wpdb->terms,'term_id','1=1',['name']],
 ['Category/brand/tag descriptions',$wpdb->term_taxonomy,'term_taxonomy_id','1=1',['description']],
 ['Image alt and menu text',$wpdb->postmeta,'meta_id',"meta_key IN ('_wp_attachment_image_alt','_menu_item_title','_menu_item_description','_menu_item_attr_title')",['meta_value']],
 ['Product variation terms',$wpdb->postmeta,'meta_id',"LEFT(meta_key,10)='attribute_' AND post_id IN (SELECT ID FROM {$wpdb->posts} WHERE post_type='product_variation')",['meta_value']],
 ['Shipping zone names',$wpdb->prefix . 'woocommerce_shipping_zones','zone_id','1=1',['zone_name']],
];
function ident_c360($s) { if (!preg_match('/^[A-Za-z0-9_]+$/D',$s)) throw new RuntimeException('Invalid SQL identifier.'); return '`'.$s.'`'; }
$transaction = false;
try {
    if ($prepare) {
        $tables = array_unique(array_column($sets, 1));
        $woo_tables = ['woocommerce_sessions', 'wc_orders', 'wc_orders_meta', 'wc_order_addresses',
            'wc_order_operational_data', 'woocommerce_order_items', 'woocommerce_order_itemmeta'];
        foreach ($woo_tables as $suffix) {
            $tables[] = $wpdb->prefix . $suffix;
        }
        $sql_mode = $wpdb->get_var('SELECT @@SESSION.sql_mode');
        $allow_zeros = implode(',', array_diff(explode(',', $sql_mode), ['NO_ZERO_DATE', 'NO_ZERO_IN_DATE']));
        if ($wpdb->query($wpdb->prepare('SET SESSION sql_mode=%s', $allow_zeros)) === false) {
            throw new RuntimeException('Cannot set the migration session SQL mode.');
        }
        try {
            foreach ($tables as $table) {
                $schema = $wpdb->get_row($wpdb->prepare(
                    'SELECT ENGINE, TABLE_COLLATION FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s',
                    $table
                ), ARRAY_A);
                if ($wpdb->last_error || (!$schema && in_array($table, array_column($sets, 1), true))) {
                    throw new RuntimeException('Cannot read schema for ' . $table);
                }
                if (!$schema || (strtoupper($schema['ENGINE']) === 'INNODB' && $schema['TABLE_COLLATION'] === 'utf8mb4_unicode_ci')) {
                    continue;
                }
                $quoted = ident_c360($table);
                if ($wpdb->query("ALTER TABLE $quoted ENGINE=InnoDB, CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci") === false) {
                    throw new RuntimeException('Schema preparation stopped at ' . $table);
                }
                echo "Prepared $table.\n";
            }
        } finally {
            $wpdb->query($wpdb->prepare('SET SESSION sql_mode=%s', $sql_mode));
        }
        echo "Schema preparation complete.\n";
        exit(0);
    }
    echo "=== C360 VIETNAMESE REPAIR ".($apply?'(APPLY)':'(PREVIEW ONLY)')." ===\nDatabase verified: c360_shopdongho\n";
    if ($apply) {
        foreach (array_unique(array_column($sets,1)) as $table) {
            $engine = $wpdb->get_var($wpdb->prepare('SELECT ENGINE FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s',$table));
            if (strtoupper((string)$engine) !== 'INNODB' || $wpdb->last_error) throw new RuntimeException('Transactional table check failed.');
        }
        if ($wpdb->query('START TRANSACTION') === false) throw new RuntimeException('Cannot start transaction.');
        $transaction = true;
    }
    $changes=[];
    foreach ($sets as [$label,$table,$pk,$where,$fields]) {
        $qt=ident_c360($table); $qi=ident_c360($pk);
        if ($apply) {
            foreach ($fields as $field) {
                $charset = $wpdb->get_var($wpdb->prepare(
                    'SELECT CHARACTER_SET_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s',
                    $table, $field
                ));
                if ($charset !== 'utf8mb4' || $wpdb->last_error) {
                    throw new RuntimeException('Expected utf8mb4 for ' . $table . '.' . $field . '.');
                }
            }
        }
        $cols=implode(',', array_map('ident_c360',array_merge([$pk],$fields)));
        $rows=$wpdb->get_results("SELECT $cols FROM $qt WHERE $where".($apply?' FOR UPDATE':''),ARRAY_A);
        if ($wpdb->last_error || !is_array($rows)) throw new RuntimeException('Read failed: '.$label);
        $count=0; $skipped=0; $remaining=0;
        foreach ($rows as $row) foreach ($fields as $field) {
            $old=(string)$row[$field];
            if (c360_is_serialized_like($old) || strpos($old,"\u{fffd}")!==false || !preg_match('//u',$old)) { $skipped++; continue; }
            $new=c360_repair_candidate($old);
            if ($new === $old) continue;
            if (c360_repair_candidate($new)!==$new) $remaining++;
            $changes[]=[$qt,$qi,(int)$row[$pk],ident_c360($field),$old,$new]; $count++;
        }
        printf("%s: candidates=%d, skipped=%d, further_pass_candidates=%d\n",$label,$count,$skipped,$remaining);
    }
    $qt = ident_c360($wpdb->options);
    $count = 0;
    foreach ($checkout_options as $name => $keys) {
        $row = $wpdb->get_row($wpdb->prepare(
            "SELECT option_id, option_value FROM $qt WHERE option_name=%s" . ($apply ? ' FOR UPDATE' : ''),
            $name
        ), ARRAY_A);
        if ($wpdb->last_error) {
            throw new RuntimeException('Cannot read checkout option.');
        }
        if (!$row) {
            continue;
        }
        $old = $row['option_value'];
        $candidate = c360_repair_candidate($old);
        if ($candidate === $old) {
            continue;
        }
        $decoded = @unserialize($candidate, ['allowed_classes' => false]);
        if (!is_array($decoded) || array_keys($decoded) !== $keys || serialize($decoded) !== $candidate) {
            throw new RuntimeException('Checkout option does not round-trip safely: ' . $name);
        }
        foreach ($decoded as $key => $value) {
            if (!is_string($value) && !($key === 'enable_for_methods' && $value === [])) {
                throw new RuntimeException('Unexpected value in checkout option: ' . $name);
            }
        }
        if ($name === 'woocommerce_cod_settings') {
            $decoded['instructions'] = str_replace('Shop Đồng Hồ', 'C360 Mobile', $decoded['instructions']);
        }
        $changes[] = [$qt, 'option_id', (int) $row['option_id'], 'option_value', $old, serialize($decoded)];
        $count++;
    }
    printf("Serialized checkout settings: candidates=%d\n", $count);
    $qt = ident_c360($wpdb->postmeta);
    $posts = ident_c360($wpdb->posts);
    $attributes = $wpdb->get_results(
        "SELECT meta_id, meta_value FROM $qt WHERE meta_key='_product_attributes' AND post_id IN (
            SELECT ID FROM $posts WHERE post_type IN ('product','product_variation')
        )" . ($apply ? ' FOR UPDATE' : ''),
        ARRAY_A
    );
    if ($wpdb->last_error) {
        throw new RuntimeException('Cannot read product attributes.');
    }
    $count = 0;
    foreach ($attributes as $row) {
        $old = $row['meta_value'];
        $candidate = c360_repair_candidate($old);
        if ($candidate === $old) {
            continue;
        }
        $decoded = @unserialize($candidate, ['allowed_classes' => false]);
        if (!is_array($decoded) || serialize($decoded) !== $candidate) {
            throw new RuntimeException('Product attributes cannot round-trip safely at meta ID ' . $row['meta_id']);
        }
        foreach ($decoded as $attribute) {
            if (!is_array($attribute) || !is_string($attribute['name'] ?? null) || !is_string($attribute['value'] ?? null)
                || array_diff_key($attribute, array_flip(['name','value','position','is_visible','is_variation','is_taxonomy']))
                || array_filter($attribute, static function ($value) { return !is_scalar($value); })) {
                throw new RuntimeException('Unexpected product attribute structure at meta ID ' . $row['meta_id']);
            }
        }
        $changes[] = [$qt, 'meta_id', (int) $row['meta_id'], 'meta_value', $old, serialize($decoded)];
        $count++;
    }
    printf("Serialized product attributes: candidates=%d\n", $count);
    echo 'Total candidates: '.count($changes)."\n";
    if (!$apply) { echo "PREVIEW COMPLETE - no data changed.\n"; exit(0); }
    if (count($changes) !== $expected) {
        throw new RuntimeException('Candidate count changed. Run the preview again.');
    }
    $updated=0;
    foreach ($changes as [$qt,$qi,$id,$qf,$old,$new]) {
        $sql=$wpdb->prepare("UPDATE $qt SET $qf=%s WHERE $qi=%d AND BINARY $qf=BINARY %s",$new,$id,$old);
        if ($wpdb->query($sql) !== 1 || $wpdb->last_error) throw new RuntimeException('Update failed or source changed; transaction will roll back.');
        $actual=$wpdb->get_var($wpdb->prepare("SELECT $qf FROM $qt WHERE $qi=%d",$id));
        if ($wpdb->last_error || $actual !== $new) throw new RuntimeException('Verification failed; transaction will roll back.');
        $updated++;
    }
    if ($wpdb->query('COMMIT') === false) throw new RuntimeException('Commit failed. Check database before retrying.');
    $transaction=false;
    echo "REPAIR COMPLETE - $updated field values updated. Original backup retained.\n";
    echo "Run the read-only audit again; check browser with Ctrl+F5 after starting Apache.\n";
} catch (Throwable $e) {
    if ($transaction) { $ok=$wpdb->query('ROLLBACK'); echo $ok===false?"ROLLBACK FAILED - inspect database.\n":"Transaction rolled back.\n"; }
    stop_c360($e->getMessage());
}
