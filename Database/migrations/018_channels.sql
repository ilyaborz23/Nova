-- WhatsApp and Instagram: customers write there, the same bot answers, the owner sees the chats in the inbox.
-- Run once on an existing NovaDB (a fresh import of NovaDb.sql already has it)
--   mysql -u root -p < Database/migrations/018_channels.sql
USE `NovaDB`;

ALTER TABLE `conversations`
  ADD COLUMN `channel` enum('site','whatsapp','instagram') NOT NULL DEFAULT 'site' AFTER `business_id`,
  ADD COLUMN `channel_user` varchar(100) DEFAULT NULL AFTER `channel`,
  ADD COLUMN `channel_name` varchar(100) DEFAULT NULL AFTER `channel_user`,
  ADD KEY `idx_conversations_channel` (`business_id`, `channel`, `channel_user`);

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
