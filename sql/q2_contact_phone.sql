-- 巡检项 D02：联系人手机号格式错误数（全量在册联系人，按中国大陆手机号规则）
-- 只读 SELECT；数据源：contacts（软删除过滤 deleted_at IS NULL）。
-- 判定：1 开头 11 位、第二位 3-9；空值单独计列，便于区分「未填」与「填错」。
WITH p AS (
    SELECT (current_date - 1)::date AS d
)
SELECT p.d                                                        AS stat_date,
       count(*)                                                   AS contacts_total,
       count(*) FILTER (WHERE c.phone IS NULL OR btrim(c.phone) = '')          AS phone_missing,
       count(*) FILTER (WHERE c.phone IS NOT NULL AND btrim(c.phone) <> ''
                          AND btrim(c.phone) !~ '^1[3-9][0-9]{9}$')           AS phone_invalid
FROM contacts c, p
WHERE c.deleted_at IS NULL
GROUP BY p.d;
