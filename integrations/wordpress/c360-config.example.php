<?php
// Add these definitions to wp-config.php before loading wp-settings.php.
define('C360_CHAT_URL', getenv('C360_CHAT_URL') ?: '');
define('C360_CHAT_SECRET', getenv('C360_CHAT_SECRET') ?: '');
define('C360_WOOCOMMERCE_WEBHOOK_URL', getenv('C360_WOOCOMMERCE_WEBHOOK_URL') ?: '');
define('C360_CONSULTATION_URL', getenv('C360_CONSULTATION_URL') ?: '');
define('C360_CONSULTATION_SECRET', getenv('C360_CONSULTATION_SECRET') ?: '');
define('C360_MESSENGER_URL', getenv('C360_MESSENGER_URL') ?: 'https://m.me/1287737994416310');
