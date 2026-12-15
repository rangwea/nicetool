-- 公共工具检索档案新增表。由有 CREATE 权限的账号在目标数据库执行。
-- 不迁移或公开旧个人反馈，不删除旧表。
SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS tool_discovery_contributions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    tool_id INT NOT NULL,
    source_sha256 VARCHAR(64) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_by VARCHAR(160) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_by VARCHAR(160) NOT NULL DEFAULT '',
    reviewed_at DATETIME NULL,
    review_reason VARCHAR(1000) NOT NULL DEFAULT '',
    KEY ix_tool_discovery_contributions_tool_id (tool_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS tool_discovery_revisions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    tool_id INT NOT NULL,
    action VARCHAR(50) NOT NULL,
    actor VARCHAR(160) NOT NULL,
    contribution_id INT NULL,
    before_json LONGTEXT NOT NULL,
    after_json LONGTEXT NOT NULL,
    reason VARCHAR(1000) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY ix_tool_discovery_revisions_tool_id (tool_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

