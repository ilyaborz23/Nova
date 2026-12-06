-- Nova chat database (MySQL 8)
-- Import: mysql -u root -p < GeminiDb.sql   (or MySQL Workbench > Server > Data Import)

CREATE DATABASE IF NOT EXISTS GeminiDB
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE GeminiDB;

DROP TABLE IF EXISTS messages;
DROP TABLE IF EXISTS conversations;

-- One row per conversation. The UUID tells conversations apart.
CREATE TABLE conversations (
  id         CHAR(36)     NOT NULL,
  title      VARCHAR(100) NOT NULL DEFAULT 'New chat',
  created_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id)
) ENGINE=InnoDB;

-- One row per message. "role" tells who said it: the user or the chat (assistant).
CREATE TABLE messages (
  id              INT          NOT NULL AUTO_INCREMENT,
  conversation_id CHAR(36)     NOT NULL,
  role            ENUM('user', 'assistant') NOT NULL,
  content         TEXT         NOT NULL,
  created_at      DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_messages_conversation (conversation_id, id),
  CONSTRAINT fk_messages_conversation
    FOREIGN KEY (conversation_id) REFERENCES conversations (id)
    ON DELETE CASCADE
) ENGINE=InnoDB;

-- Sample data, so the tables are not empty after import
INSERT INTO conversations (id, title) VALUES
  ('3f1c2a8e-0b6d-4c1e-9a57-1d2e3f4a5b6c', 'What is React?');

INSERT INTO messages (conversation_id, role, content) VALUES
  ('3f1c2a8e-0b6d-4c1e-9a57-1d2e3f4a5b6c', 'user', 'What is React?'),
  ('3f1c2a8e-0b6d-4c1e-9a57-1d2e3f4a5b6c', 'assistant', 'React is a JavaScript library for building user interfaces out of reusable components.'),
  ('3f1c2a8e-0b6d-4c1e-9a57-1d2e3f4a5b6c', 'user', 'Who created it?'),
  ('3f1c2a8e-0b6d-4c1e-9a57-1d2e3f4a5b6c', 'assistant', 'React was created at Facebook (now Meta) by Jordan Walke and released as open source in 2013.');
