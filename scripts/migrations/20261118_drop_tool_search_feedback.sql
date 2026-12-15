-- 已确认 tool_search_feedback 无历史数据。
-- 先部署不再使用旧反馈表的版本，再由有权限账号在目标数据库执行。
-- 此脚本不会由应用启动自动执行。
DROP TABLE IF EXISTS tool_search_feedback;
