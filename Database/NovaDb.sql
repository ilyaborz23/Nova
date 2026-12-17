-- Nova for Business - database schema
-- Import: mysql -u root -p < Database/NovaDb.sql   (or Workbench: Server > Data Import)

CREATE DATABASE IF NOT EXISTS `NovaDB` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `NovaDB`;

-- A business owner: logs in to the dashboard
CREATE TABLE `owners` (
  `id` int NOT NULL AUTO_INCREMENT,
  `email` varchar(255) NOT NULL,
  `password_hash` varchar(100) NOT NULL,
  -- A Nova platform admin: sees every business in /admin. Set with: python make_admin.py <email>
  `is_admin` tinyint(1) NOT NULL DEFAULT 0,
  -- Two-factor login (authenticator app). `totp_secret` is encrypted with TOTP_ENCRYPTION_KEY.
  -- `totp_last_step`: the last 30-second step whose code was used, so a code works only once.
  `totp_secret` varchar(255) DEFAULT NULL,
  `totp_enabled` tinyint(1) NOT NULL DEFAULT 0,
  `totp_last_step` bigint DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_owners_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- One-time recovery codes for a lost phone (stored as HMAC-SHA256, never in plain text)
CREATE TABLE `recovery_codes` (
  `id` int NOT NULL AUTO_INCREMENT,
  `owner_id` int NOT NULL,
  `code_hash` char(64) NOT NULL,
  `used_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_recovery_owner` (`owner_id`),
  CONSTRAINT `fk_recovery_owner` FOREIGN KEY (`owner_id`) REFERENCES `owners` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- A business (one per owner). `slug` is its public address: /chat/{slug}
CREATE TABLE `businesses` (
  `id` int NOT NULL AUTO_INCREMENT,
  `owner_id` int NOT NULL,
  `slug` varchar(60) NOT NULL,
  `name` varchar(100) NOT NULL,
  `description` text,
  `services` text,
  `working_hours` varchar(255) DEFAULT NULL,
  -- Booking hours by weekday (JSON): {"enabled": true, "days": {"sun": ["09:00", "18:00"], ..., "sat": null}}.
  -- When enabled, the bot books only inside them (null = closed that day).
  `opening_hours` varchar(600) DEFAULT NULL,
  -- 0 = the bot takes no bookings (e.g. a shop). `shop_url` / `shop_platform`: the online store whose catalog is
  -- imported and whose cart the chat adds to ('site': any other store, read from its pages, without the cart;
  -- `shop_url` can then be several category pages separated by spaces). `currency`: of the products' prices. `display_currency`: the chat
  -- shows them converted into it (about, at the day's rate); '' = as in the store.
  `bookings_enabled` tinyint(1) NOT NULL DEFAULT 1,
  `shop_url` varchar(1000) DEFAULT NULL,
  `shop_platform` enum('shopify','woocommerce','site') DEFAULT NULL,
  `currency` char(3) NOT NULL DEFAULT 'ILS',
  `display_currency` char(3) NOT NULL DEFAULT '',
  `tone` varchar(255) DEFAULT NULL,
  `greeting` varchar(255) DEFAULT NULL,
  `timezone` varchar(64) NOT NULL DEFAULT 'Asia/Jerusalem',
  -- The chat widget on the business's site: bot name, button color, language, icon (PNG/JPEG/WEBP/GIF)
  `bot_name` varchar(50) DEFAULT NULL,
  -- The chat's welcome screen: a short line under the name, and up to 3 quick-reply buttons as JSON:
  -- [{"label": "Prices", "url": null}, {"label": "Book online", "url": "https://..."}] (no url = sends the label)
  `tagline` varchar(100) DEFAULT NULL,
  `quick_replies` text,
  -- The main button, always shown above the message box: its text and link (https:// or a Nova path)
  `cta_label` varchar(60) DEFAULT NULL,
  `cta_url` varchar(500) DEFAULT NULL,
  `brand_color` char(7) NOT NULL DEFAULT '#6d4aff',
  `widget_theme` varchar(500) DEFAULT NULL,
  `widget_language` enum('en','he','ru') NOT NULL DEFAULT 'en',
  `avatar` mediumblob,
  `avatar_type` varchar(20) DEFAULT NULL,
  `avatar_version` int NOT NULL DEFAULT 0,
  -- 0 = blocked by a Nova admin: the chat is off and the owner cannot log in
  `is_active` tinyint(1) NOT NULL DEFAULT 1,
  -- The plan (Backend/utils/plans.py): social 199 ₪ (no chat on a website), start 249, business 449 (1000 chats),
  -- shop 749 (products). `trial_ends_at` (UTC): until then a new business tries everything.
  `plan` enum('social','start','business','shop') NOT NULL DEFAULT 'start',
  `trial_ends_at` datetime DEFAULT NULL,
  -- Does not pay (Nova's own chat, a friend): keeps its plan, left out of the admin panel's money a month
  `is_free` tinyint(1) NOT NULL DEFAULT 0,
  -- The admin's own limit of new customer chats per calendar month (NULL = the plan's),
  -- the month ('2026-12') the owner was last emailed that the limit was reached, and that 80% was used
  `monthly_chat_limit` int DEFAULT NULL,
  `limit_notified_month` char(7) DEFAULT NULL,
  `limit_warned_month` char(7) DEFAULT NULL,
  -- Notifications to the owner about new leads, bookings and customers asking for a person.
  -- Empty email / WhatsApp number = that channel is off. WhatsApp: international digits, e.g. 972521234567
  `notify_email` varchar(255) DEFAULT NULL,
  `notify_whatsapp` varchar(20) DEFAULT NULL,
  `notify_language` enum('en','he','ru') NOT NULL DEFAULT 'en',
  `notify_leads` tinyint(1) NOT NULL DEFAULT 1,
  `notify_bookings` tinyint(1) NOT NULL DEFAULT 1,
  `notify_handoff` tinyint(1) NOT NULL DEFAULT 1,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_businesses_slug` (`slug`),
  UNIQUE KEY `uq_businesses_owner` (`owner_id`),
  CONSTRAINT `fk_businesses_owner` FOREIGN KEY (`owner_id`) REFERENCES `owners` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Knowledge base: an uploaded file...
CREATE TABLE `documents` (
  `id` int NOT NULL AUTO_INCREMENT,
  `business_id` int NOT NULL,
  `filename` varchar(255) NOT NULL,
  `chunk_count` int NOT NULL DEFAULT 0,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_documents_business` (`business_id`),
  CONSTRAINT `fk_documents_business` FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ...cut into chunks. `embedding` is the chunk's Gemini embedding (float32 array, 768 numbers)
CREATE TABLE `document_chunks` (
  `id` int NOT NULL AUTO_INCREMENT,
  `document_id` int NOT NULL,
  `business_id` int NOT NULL,
  `chunk_index` int NOT NULL,
  `content` text NOT NULL,
  `embedding` blob NOT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_chunks_business` (`business_id`),
  CONSTRAINT `fk_chunks_document` FOREIGN KEY (`document_id`) REFERENCES `documents` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_chunks_business` FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- A customer's chat with a business. `id` is a UUID only the customer's browser knows.
-- `mode`: who answers the customer - the bot, or a person from the business (human handoff).
-- `needs_human`: the customer asked for a person and nobody has answered yet.
-- `human_since`: when the conversation was handed to a person.
CREATE TABLE `conversations` (
  `id` char(36) NOT NULL,
  `business_id` int NOT NULL,
  -- Where the customer writes, their id there (a WhatsApp number, an Instagram id) and their name there
  `channel` enum('site','whatsapp','instagram') NOT NULL DEFAULT 'site',
  `channel_user` varchar(100) DEFAULT NULL,
  `channel_name` varchar(100) DEFAULT NULL,
  `title` varchar(100) NOT NULL DEFAULT 'New chat',
  `mode` enum('bot','human') NOT NULL DEFAULT 'bot',
  `needs_human` tinyint(1) NOT NULL DEFAULT 0,
  `human_since` datetime DEFAULT NULL,
  -- The owner's view of the customer: a lead or a booking from the bot moves a new chat to 'interested'
  `status` enum('new','interested','customer','irrelevant') NOT NULL DEFAULT 'new',
  -- The team's own notes about the customer (never shown to the customer or the bot)
  `notes` text DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_conversations_business` (`business_id`, `created_at`),
  KEY `idx_conversations_channel` (`business_id`, `channel`, `channel_user`),
  CONSTRAINT `fk_conversations_business` FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- `role`: user (the customer), assistant (the bot) or owner (a person from the business)
CREATE TABLE `messages` (
  `id` int NOT NULL AUTO_INCREMENT,
  `conversation_id` char(36) NOT NULL,
  `role` enum('user','assistant','owner') NOT NULL,
  `content` text NOT NULL,
  -- What an assistant message shows besides its text (product cards, answer buttons), as JSON
  `cards` text DEFAULT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_messages_conversation` (`conversation_id`, `id`),
  CONSTRAINT `fk_messages_conversation` FOREIGN KEY (`conversation_id`) REFERENCES `conversations` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- A contact the bot collected: "call me back"
CREATE TABLE `leads` (
  `id` int NOT NULL AUTO_INCREMENT,
  `business_id` int NOT NULL,
  `conversation_id` char(36) DEFAULT NULL,
  `name` varchar(100) NOT NULL,
  `phone` varchar(40) NOT NULL,
  `note` varchar(500) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_leads_business` (`business_id`, `created_at`),
  CONSTRAINT `fk_leads_business` FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_leads_conversation` FOREIGN KEY (`conversation_id`) REFERENCES `conversations` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- A booking the bot made: saved as 'confirmed', the owner can cancel it ('new' = made before 2026-12-16).
-- `starts_at` is in the business's own time zone.
CREATE TABLE `bookings` (
  `id` int NOT NULL AUTO_INCREMENT,
  `business_id` int NOT NULL,
  `conversation_id` char(36) DEFAULT NULL,
  `name` varchar(100) NOT NULL,
  `phone` varchar(40) NOT NULL,
  `service` varchar(150) NOT NULL,
  `starts_at` datetime NOT NULL,
  -- When the service ends: no two bookings that are not cancelled may overlap
  `ends_at` datetime NOT NULL,
  `note` varchar(500) DEFAULT NULL,
  `status` enum('new','confirmed','cancelled') NOT NULL DEFAULT 'new',
  -- The event in the owner's Google Calendar (deleted from there when the booking is cancelled)
  `calendar_event_id` varchar(255) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_bookings_business` (`business_id`, `starts_at`),
  CONSTRAINT `fk_bookings_business` FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_bookings_conversation` FOREIGN KEY (`conversation_id`) REFERENCES `conversations` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- The business's catalog: the bot finds products, shows them as cards, and on a Shopify store adds them to the cart.
CREATE TABLE `products` (
  `id` int NOT NULL AUTO_INCREMENT,
  `business_id` int NOT NULL,
  `source` enum('csv','shopify','woocommerce','site') NOT NULL DEFAULT 'csv',
  -- The product's id in the shop (Shopify / WooCommerce product id, the "id" column of the CSV, or for
  -- 'site' a hash of the product page's address)
  `external_id` varchar(64) DEFAULT NULL,
  `title` varchar(255) NOT NULL,
  `description` text,
  `category` varchar(150) DEFAULT NULL,
  `price` decimal(10,2) DEFAULT NULL,
  -- The old price, shown crossed out
  `compare_price` decimal(10,2) DEFAULT NULL,
  `url` varchar(1000) DEFAULT NULL,
  -- Any other store: a link on the store's site that adds this product to its cart (from the CSV)
  `cart_url` varchar(1000) DEFAULT NULL,
  -- JSON list of https image addresses (the shop's own, not copied to Nova)
  `images` text,
  -- JSON list of what goes into the cart: sizes/colors [{"id": "4410...", "title": "S", "price": 959.94,
  -- "available": true}], or one item without a title
  `variants` text,
  `in_stock` tinyint(1) NOT NULL DEFAULT 1,
  `rating` decimal(2,1) DEFAULT NULL,
  `rating_count` int DEFAULT NULL,
  -- Gemini embedding of the product's text (float32 array), for finding products by meaning
  `embedding` blob,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_products_external` (`business_id`, `external_id`),
  CONSTRAINT `fk_products_business` FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Reading the products of any online store from its pages (runs in the background).
CREATE TABLE `store_imports` (
  `id` int NOT NULL AUTO_INCREMENT,
  `business_id` int NOT NULL,
  -- The store's address, or its category pages separated by spaces
  `url` varchar(1000) NOT NULL,
  `status` enum('running','done','failed','cancelled') NOT NULL DEFAULT 'running',
  `pages_done` int NOT NULL DEFAULT 0,
  `pages_total` int NOT NULL DEFAULT 0,
  `found` int NOT NULL DEFAULT 0,
  `result` text,
  `error` varchar(500) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  -- A running import reports here every few seconds: an old time = it was cut by a server restart
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `finished_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_store_imports_business` (`business_id`, `id`),
  CONSTRAINT `fk_store_imports_business` FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- A business's connections to other systems.
-- google_calendar: `account` = the Google email, `secret` = the refresh token (encrypted with TOTP_ENCRYPTION_KEY).
-- webhook: `account` = the URL that gets new leads and bookings, `secret` = the signing key (encrypted).
-- availability: `account` = the URL Nova asks for the CRM's busy times, `secret` = the signing key (encrypted).
-- `last_error`: the latest failure, shown to the owner on the Integrations page.
CREATE TABLE `integrations` (
  `id` int NOT NULL AUTO_INCREMENT,
  `business_id` int NOT NULL,
  `provider` enum('google_calendar','webhook','availability') NOT NULL,
  `account` varchar(500) DEFAULT NULL,
  `secret` text,
  `last_error` varchar(500) DEFAULT NULL,
  `last_error_at` datetime DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_integrations_business_provider` (`business_id`, `provider`),
  CONSTRAINT `fk_integrations_business` FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- A business's WhatsApp number (external_id = phone number id) or Instagram account. `secret` = the token (encrypted).
CREATE TABLE `channels` (
  `id` int NOT NULL AUTO_INCREMENT,
  `business_id` int NOT NULL,
  `channel` enum('whatsapp','instagram') NOT NULL,
  `external_id` varchar(64) NOT NULL,
  `account` varchar(150) DEFAULT NULL,
  `secret` text NOT NULL,
  `token_expires_at` datetime DEFAULT NULL,
  `last_error` varchar(500) DEFAULT NULL,
  `last_error_at` datetime DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_channels_business` (`business_id`, `channel`),
  UNIQUE KEY `uq_channels_external` (`channel`, `external_id`),
  CONSTRAINT `fk_channels_business` FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Ids of messages already handled: Meta may send the same one twice
CREATE TABLE `channel_messages` (
  `message_id` varchar(255) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`message_id`),
  KEY `idx_channel_messages_created` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- "Learn from your website": Nova reads the business's site and fills in its settings and knowledge base.
-- `step` / `progress` (0-100) drive the progress screen; `result` is a JSON summary of what was found.
CREATE TABLE `site_imports` (
  `id` int NOT NULL AUTO_INCREMENT,
  `business_id` int NOT NULL,
  `url` varchar(500) NOT NULL,
  -- From the sign-up wizard: "What are you looking for?" (optional)
  `goal` varchar(500) DEFAULT NULL,
  `status` enum('running','done','failed') NOT NULL DEFAULT 'running',
  `step` enum('reading','learning','saving','done') NOT NULL DEFAULT 'reading',
  `progress` tinyint NOT NULL DEFAULT 0,
  `pages` int NOT NULL DEFAULT 0,
  `result` text,
  `error` varchar(500) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `finished_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_site_imports_business` (`business_id`, `created_at`),
  CONSTRAINT `fk_site_imports_business` FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rate_limits (
    bucket BINARY(32) PRIMARY KEY,
    hits JSON NOT NULL,
    expires_at DOUBLE NOT NULL,
    INDEX (expires_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ai_usage (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  business_id INT NULL,
  answer_id CHAR(32) NULL,
  operation VARCHAR(32) NOT NULL,
  model VARCHAR(128) NOT NULL,
  input_tokens INT UNSIGNED NULL,
  cached_tokens INT UNSIGNED NOT NULL,
  output_tokens INT UNSIGNED NOT NULL,
  thinking_tokens INT UNSIGNED NOT NULL,
  cost_usd DECIMAL(18,9) NULL,
  recorded_at DATETIME(6) NOT NULL,
  INDEX (recorded_at, business_id),
  INDEX (answer_id),
  FOREIGN KEY (business_id) REFERENCES businesses(id) ON DELETE CASCADE
) ENGINE=InnoDB;
