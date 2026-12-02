<?php
/**
 * Plugin Name: C360 Mobile CRM Chat
 * Description: Website Live Chat for the native Frappe Inbox.
 * Version: 1.1.0
 */
defined('ABSPATH') || exit;

function c360chat_local_endpoint($url) {
    return defined('C360_CHAT_URL') && C360_CHAT_URL === $url
        && $url === 'http://127.0.0.1:8000/api/method/cellphones_c360.api.chat.bridge';
}

add_filter('http_request_host_is_external', static function ($allowed, $host, $url) {
    return $allowed || c360chat_local_endpoint($url);
}, 10, 3);
add_filter('http_allowed_safe_ports', static function ($ports, $host, $url) {
    if (c360chat_local_endpoint($url)) {
        $ports[] = 8000;
    }
    return $ports;
}, 10, 3);

function c360chat_bridge($payload) {
    if (!defined('C360_CHAT_URL') || !C360_CHAT_URL || !defined('C360_CHAT_SECRET') || strlen(C360_CHAT_SECRET) < 40) {
        return new WP_Error('setup', 'Chưa cấu hình kết nối Frappe CRM.');
    }
    if (!c360chat_local_endpoint(C360_CHAT_URL) && wp_parse_url(C360_CHAT_URL, PHP_URL_SCHEME) !== 'https') {
        return new WP_Error('setup', 'Chưa cấu hình kết nối Frappe CRM.');
    }
    $body = wp_json_encode($payload, JSON_UNESCAPED_UNICODE);
    if ($body === false) {
        return new WP_Error('chat_data', 'Dữ liệu trò chuyện không hợp lệ.');
    }
    $timestamp = (string) time();
    $headers = [
        'Content-Type' => 'application/json',
        'X-C360-Timestamp' => $timestamp,
        'X-C360-Signature' => base64_encode(hash_hmac('sha256', $timestamp . '.' . $body, C360_CHAT_SECRET, true)),
    ];
    if (c360chat_local_endpoint(C360_CHAT_URL)) {
        $headers['Host'] = 'crm.localhost:8000';
    }
    $response = wp_safe_remote_post(C360_CHAT_URL, [
        'timeout' => 10, 'redirection' => 0, 'headers' => $headers, 'body' => $body,
    ]);
    if (is_wp_error($response)) {
        error_log('C360 chat: delivery error ' . $response->get_error_code());
        return new WP_Error('crm_offline', 'Chưa kết nối được Frappe CRM.');
    }
    $code = (int) wp_remote_retrieve_response_code($response);
    $json = json_decode(wp_remote_retrieve_body($response), true);
    if ($code !== 200 || !isset($json['message']) || !is_array($json['message'])) {
        error_log('C360 chat: bridge HTTP ' . $code);
        return new WP_Error('crm_error', 'CRM chưa xử lý được yêu cầu chat. Vui lòng thử lại.');
    }
    return $json['message'];
}

function c360chat_session_token($bootstrap) {
    $user_id = get_current_user_id();
    if ($user_id) {
        return hash_hmac('sha256', 'c360chat:wp-user:' . $user_id, wp_salt('auth'));
    }
    $name = 'c360_chat_session';
    $token = $_COOKIE[$name] ?? '';
    if (is_string($token) && preg_match('/^[a-f0-9]{64}$/D', $token)) {
        return $token;
    }
    if (!$bootstrap) {
        return '';
    }
    $token = bin2hex(random_bytes(32));
    setcookie($name, $token, [
        'expires' => time() + 30 * DAY_IN_SECONDS,
        'path' => COOKIEPATH ?: '/',
        'secure' => is_ssl(),
        'httponly' => true,
        'samesite' => 'Lax',
    ]);
    return $token;
}

function c360chat_value($key, $textarea = false) {
    $value = $_POST[$key] ?? '';
    if (!is_string($value)) {
        return '';
    }
    $value = wp_unslash($value);
    return trim($textarea ? sanitize_textarea_field($value) : sanitize_text_field($value));
}

function c360chat_at_most($value, $length) {
    return preg_match('/^.{0,' . $length . '}$/usD', $value) === 1;
}

add_action('wp_ajax_nopriv_c360_crm_chat', 'c360chat_ajax');
add_action('wp_ajax_c360_crm_chat', 'c360chat_ajax');
function c360chat_ajax() {
    nocache_headers();
    $nonce = c360chat_value('nonce');
    if (!wp_verify_nonce($nonce, 'c360_crm_chat')) {
        wp_send_json_error(['message' => 'Phiên truy cập không hợp lệ. Hãy tải lại trang.'], 403);
    }
    $operation = c360chat_value('operation');
    if (!in_array($operation, ['open', 'poll', 'send'], true)) {
        wp_send_json_error(['message' => 'Thao tác không được hỗ trợ.'], 400);
    }
    $token = c360chat_session_token($operation === 'poll');
    if (!$token) {
        wp_send_json_error(['message' => 'Hãy mở lại khung chat để bắt đầu phiên.'], 403);
    }
    $ip = $_SERVER['REMOTE_ADDR'] ?? 'local';
    $limit = $operation === 'poll' ? 60 : ($operation === 'open' ? 8 : 18);
    $scope = $operation === 'poll' ? $token : $ip;
    $period = $operation === 'open' ? HOUR_IN_SECONDS : MINUTE_IN_SECONDS;
    $key = 'c360chat_' . substr(hash_hmac('sha256', $scope . '|' . $operation, wp_salt()), 0, 32);
    $used = (int) get_transient($key);
    if ($used >= $limit) {
        wp_send_json_error(['message' => 'Gửi quá thường xuyên. Hãy thử lại sau.'], 429);
    }
    set_transient($key, $used + 1, $period);

    $payload = ['action' => $operation, 'token' => $token];
    if ($operation !== 'poll') {
        $content = c360chat_value('content', true);
        $id = c360chat_value('request_id');
        if ($content === '' || !c360chat_at_most($content, 1500)
            || !preg_match('/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/iD', $id)) {
            wp_send_json_error(['message' => 'Tin nhắn phải có từ 1 đến 1500 ký tự.'], 400);
        }
        $payload += ['content' => $content, 'request_id' => $id];
    }
    if ($operation === 'open') {
        $name = c360chat_value('customer_name');
        $phone = c360chat_value('phone_number');
        $email = c360chat_value('email');
        $product = c360chat_value('interested_product');
        $digits = preg_replace('/[\s.()\-]/', '', $phone);
        if ($name === '' || !c360chat_at_most($name, 140) || !c360chat_at_most($product, 140)
            || strlen($phone) > 32 || !preg_match('/^(?:0|\+?84)(?:[35789][0-9]{8}|2[0-9]{9})$/D', $digits)
            || ($email !== '' && (strlen($email) > 140 || !is_email($email)))) {
            wp_send_json_error(['message' => 'Vui lòng nhập họ tên, số điện thoại Việt Nam và email hợp lệ.'], 400);
        }
        $payload += ['customer_name' => $name, 'phone_number' => $phone, 'email' => $email, 'interested_product' => $product];
    }
    if ($operation === 'poll' && ($before = c360chat_value('before')) !== '') {
        if (!preg_match('/^[a-f0-9]{64}$/D', $before)) {
            wp_send_json_error(['message' => 'Không tìm thấy mốc lịch sử.'], 400);
        }
        $payload['before'] = $before;
    }
    $result = c360chat_bridge($payload);
    if (is_wp_error($result)) {
        wp_send_json_error(['message' => $result->get_error_message()], 502);
    }
    wp_send_json_success($result);
}

function c360chat_account_contact() {
    $user_id = get_current_user_id();
    if (!$user_id) {
        return ['name' => '', 'phone' => '', 'email' => ''];
    }
    $user = wp_get_current_user();
    $name = trim(get_user_meta($user_id, 'billing_first_name', true) . ' ' . get_user_meta($user_id, 'billing_last_name', true));
    return [
        'name' => $name ?: $user->display_name,
        'phone' => get_user_meta($user_id, 'billing_phone', true),
        'email' => get_user_meta($user_id, 'billing_email', true) ?: $user->user_email,
    ];
}

add_action('wp_footer', 'c360chat_render', 90);
function c360chat_render() {
    if (is_admin()) return;
    $ajax = admin_url('admin-ajax.php');
    $nonce = wp_create_nonce('c360_crm_chat');
    $contact = c360chat_account_contact();
    ?>
<style id="c360chat-css">
#c360chat-toggle{position:fixed;z-index:999990;bottom:22px;right:22px;padding:13px 17px;border:0;border-radius:30px;background:#d21d34;color:white;font:700 14px system-ui,sans-serif;box-shadow:0 5px 19px #0004;cursor:pointer}
#c360chat-panel{display:none;position:fixed;z-index:999991;right:22px;bottom:79px;width:360px;max-width:calc(100vw - 28px);height:520px;max-height:calc(100vh - 120px);border-radius:16px;background:#fff;color:#142236;border:1px solid #e1e5ed;box-shadow:0 12px 45px #17203335;overflow:hidden;font:14px/1.4 system-ui,sans-serif;flex-direction:column}
#c360chat-panel.c360chat-open{display:flex}
#c360chat-head{background:#b71934;color:#fff;display:flex;justify-content:space-between;align-items:center;padding:14px 16px}
#c360chat-head strong{font-size:15px;color:white}
#c360chat-close{background:transparent;border:0;color:white;font-size:25px;cursor:pointer;padding:0 5px}
#c360chat-start{padding:16px;overflow-y:auto;display:grid;gap:9px}
#c360chat-panel [hidden]{display:none}
#c360chat-panel input,#c360chat-panel textarea{font:inherit;box-sizing:border-box;width:100%;padding:9px 10px;border:1px solid #ccd4e2;border-radius:8px;background:white;color:#142236;margin:0}
#c360chat-panel textarea{resize:vertical;min-height:60px}
#c360chat-panel button.c360chat-primary{background:#d21d34;border:0;border-radius:8px;padding:11px 14px;color:#fff;font-weight:700;cursor:pointer}
#c360chat-flow{display:none;flex:1;min-height:0;flex-direction:column}
#c360chat-messages{overflow-y:auto;padding:12px;flex:1;display:flex;flex-direction:column;gap:8px}
.c360chat-bubble{max-width:88%;padding:9px 12px;white-space:pre-wrap;word-break:break-word;border-radius:12px;background:#edf1f6;align-self:flex-start;color:#172033}
.c360chat-bubble.customer{background:#ffe6eb;align-self:flex-end}
.c360chat-bubble time{display:block;font-size:11px;color:#475569;margin-top:4px}
#c360chat-older{align-self:center;min-height:32px;margin:5px 0 0;color:#97152a}
#c360chat-compose{display:flex;padding:10px;gap:6px;border-top:1px solid #e2e5eb;align-items:flex-end}
#c360chat-compose textarea{height:45px;min-height:45px}
#c360chat-status{font-size:12px;color:#475569;padding:6px 12px;min-height:18px}
@media(max-width:480px){#c360chat-panel{right:10px;bottom:75px;width:calc(100vw - 20px);max-height:calc(100vh - 98px)}#c360chat-toggle{right:12px}}
</style>
<button id="c360chat-toggle" type="button" aria-controls="c360chat-panel" aria-expanded="false">💬 Tư vấn trực tuyến</button>
<section id="c360chat-panel" role="dialog" aria-label="Hỗ trợ khách hàng C360 Mobile">
  <div id="c360chat-head"><strong>C360 Mobile · Tư vấn khách hàng</strong><button id="c360chat-close" type="button" aria-label="Đóng">×</button></div>
  <div id="c360chat-start">
    <p style="margin:0">Chào bạn! Để tư vấn thuận tiện, vui lòng để lại thông tin và lời nhắn. Nhân viên sẽ phản hồi ngay trên hộp chat.</p>
    <input id="c360chat-name" maxlength="140" placeholder="Họ và tên *" aria-label="Họ và tên" autocomplete="name" value="<?php echo esc_attr($contact['name']); ?>">
    <input id="c360chat-phone" maxlength="32" placeholder="Số điện thoại *" aria-label="Số điện thoại" type="tel" autocomplete="tel" value="<?php echo esc_attr($contact['phone']); ?>">
    <input id="c360chat-email" maxlength="140" placeholder="Email (không bắt buộc)" aria-label="Email" type="email" autocomplete="email" value="<?php echo esc_attr($contact['email']); ?>">
    <input id="c360chat-product" maxlength="140" placeholder="Sản phẩm cần tư vấn" value="">
    <textarea id="c360chat-first" maxlength="1500" placeholder="Bạn cần tư vấn điều gì? *"></textarea>
    <p style="font-size:12px;margin:0;color:#64748b">Tin nhắn và thông tin liên hệ được chuyển vào hệ thống Frappe CRM để hỗ trợ tư vấn. Không mặc định đồng ý nhận quảng cáo.</p>
    <button class="c360chat-primary" id="c360chat-begin" type="button">Bắt đầu trò chuyện</button>
  </div>
  <div id="c360chat-flow"><button id="c360chat-older" type="button" hidden>Xem tin nhắn cũ</button><div id="c360chat-messages" aria-live="polite"></div><div id="c360chat-compose"><textarea id="c360chat-message" maxlength="1500" aria-label="Nội dung tin nhắn" placeholder="Nhập tin nhắn..."></textarea><button class="c360chat-primary" type="button" id="c360chat-send">Gửi</button></div></div>
  <div id="c360chat-status" role="status"></div>
</section>
<script id="c360chat-js">
(() => {
  const ajax = <?php echo wp_json_encode($ajax); ?>, nonce = <?php echo wp_json_encode($nonce); ?>;
  const el = id => document.getElementById('c360chat-' + id);
  const panel = el('panel'), openButton = el('toggle'), box = el('messages');
  const older = el('older'), startButton = el('begin'), sendButton = el('send');
  const messages = new Map();
  let ready = false, live = false, busy = false, polling = false, cursor = null;
  let attemptedSend = null;
  const status = text => { el('status').textContent = text; };
  const uuid = () => {
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    bytes[6] = (bytes[6] & 15) | 64;
    bytes[8] = (bytes[8] & 63) | 128;
    const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
    return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-');
  };
  async function api(operation, values = {}) {
    const body = new URLSearchParams({action: 'c360_crm_chat', nonce, operation, ...values});
    const response = await fetch(ajax, {method: 'POST', body, credentials: 'same-origin', cache: 'no-store'});
    const result = await response.json();
    if (!response.ok || !result.success) {
      throw new Error(result.data?.message || 'Chưa kết nối được CRM.');
    }
    return result.data;
  }
  function render(data, earlier = false) {
    if (data.status === 'Not Started') {
      ready = true;
      startButton.disabled = false;
      status('');
      return;
    }
    const first = !live;
    live = true;
    el('start').hidden = true;
    el('flow').style.display = 'flex';
    if (first || earlier) cursor = data.before;
    older.hidden = !cursor;
    const previousHeight = box.scrollHeight;
    const nearBottom = previousHeight - box.scrollTop - box.clientHeight < 72;
    let changed = false;
    for (const message of data.messages) {
      if (!messages.has(message.id)) {
        messages.set(message.id, message);
        changed = true;
      }
    }
    if (changed) {
      const rows = [...messages.values()].sort((a, b) => a.sent_at.localeCompare(b.sent_at) || a.id.localeCompare(b.id));
      const fragment = document.createDocumentFragment();
      for (const row of rows) {
        const bubble = document.createElement('div');
        bubble.className = 'c360chat-bubble ' + (row.sender === 'Customer' ? 'customer' : 'agent');
        const text = document.createElement('div');
        text.textContent = row.content;
        const time = document.createElement('time');
        time.dateTime = row.sent_at;
        time.textContent = new Date(row.sent_at).toLocaleString('vi-VN', {dateStyle: 'short', timeStyle: 'short'});
        bubble.append(text, time);
        fragment.appendChild(bubble);
      }
      box.replaceChildren(fragment);
      if (earlier) box.scrollTop += box.scrollHeight - previousHeight;
      else if (first || nearBottom) box.scrollTop = box.scrollHeight;
    }
    status(data.status === 'Resolved'
      ? 'Cuộc trò chuyện đã được giải quyết. Gửi tin nhắn để mở lại.'
      : 'Nhân viên sẽ phản hồi tại đây.');
  }
  async function poll() {
    if (!panel.classList.contains('c360chat-open') || document.hidden || polling || busy) return;
    polling = true;
    try { render(await api('poll')); }
    catch (error) { status(error.message); }
    finally { polling = false; }
  }
  function toggle(open) {
    panel.classList.toggle('c360chat-open', open);
    openButton.setAttribute('aria-expanded', String(open));
    if (open) {
      el('close').focus();
      poll();
    } else openButton.focus();
  }
  startButton.disabled = true;
  openButton.onclick = () => toggle(!panel.classList.contains('c360chat-open'));
  el('close').onclick = () => toggle(false);
  panel.onkeydown = event => { if (event.key === 'Escape') toggle(false); };
  startButton.onclick = async () => {
    if (busy || !ready || live) return;
    const values = {
      customer_name: el('name').value.trim(), phone_number: el('phone').value.trim(),
      email: el('email').value.trim(), interested_product: el('product').value.trim(),
      content: el('first').value.trim(), request_id: uuid(),
    };
    if (!values.customer_name || !values.phone_number || !values.content) {
      status('Nhập họ tên, số điện thoại và tin nhắn đầu tiên.');
      return;
    }
    busy = true;
    startButton.disabled = true;
    try { render(await api('open', values)); }
    catch (error) { status(error.message); }
    finally { busy = false; startButton.disabled = live; }
  };
  sendButton.onclick = async () => {
    if (busy || !live) return;
    const input = el('message');
    const content = input.value.trim();
    if (!content) return;
    if (attemptedSend?.content !== content) attemptedSend = {content, request_id: uuid()};
    busy = true;
    sendButton.disabled = true;
    try {
      render(await api('send', attemptedSend));
      if (input.value.trim() === content) input.value = '';
      attemptedSend = null;
      box.scrollTop = box.scrollHeight;
    } catch (error) { status(error.message); }
    finally { busy = false; sendButton.disabled = false; }
  };
  older.onclick = async () => {
    if (!cursor || busy || polling) return;
    busy = true;
    try { render(await api('poll', {before: cursor}), true); }
    catch (error) { status(error.message); }
    finally { busy = false; }
  };
  setInterval(poll, 5500);
})();

</script>
<?php
}
