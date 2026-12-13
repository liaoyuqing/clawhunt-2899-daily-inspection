-- 巡检项 D04：软删除记录数较前一日的波动（按实体表 + 合计行）
-- 只读 SELECT。本项统计的是「软删除行为」本身，所以按 auth_deleted_log.deleted_at 的日期聚合；
-- 业务表本身仍遵守软删除约定，其余巡检 SQL 一律带 deleted_at IS NULL。
-- 判定：|环比| > 20% 记 alert（前一日为 0 而当日有删除也记 alert）。
WITH p AS (
    SELECT (current_date - 1)::date AS d
),
per_entity AS (
    SELECT l.entity_table,
           count(*) FILTER (WHERE l.deleted_at >= p.d - 1 AND l.deleted_at < p.d) AS deleted_2d_ago,
           count(*) FILTER (WHERE l.deleted_at >= p.d     AND l.deleted_at < p.d + 1) AS deleted_yesterday
    FROM auth_deleted_log l, p
    WHERE l.deleted_at >= p.d - 1
      AND l.deleted_at <  p.d + 1
    GROUP BY l.entity_table
),
rows_all AS (
    SELECT entity_table, deleted_2d_ago, deleted_yesterday FROM per_entity
    UNION ALL
    SELECT 'TOTAL', sum(deleted_2d_ago), sum(deleted_yesterday) FROM per_entity
)
SELECT entity_table                          AS entity,
       deleted_2d_ago                        AS deleted_2d_ago,
       deleted_yesterday                     AS deleted_yesterday,
       CASE WHEN deleted_2d_ago = 0 THEN NULL
            ELSE round(100.0 * (deleted_yesterday - deleted_2d_ago) / deleted_2d_ago, 1)
       END                                   AS delta_pct,
       CASE WHEN deleted_2d_ago = 0 AND deleted_yesterday = 0 THEN 'ok'
            WHEN deleted_2d_ago = 0 THEN 'alert'
            WHEN abs(100.0 * (deleted_yesterday - deleted_2d_ago) / deleted_2d_ago) > 20 THEN 'alert'
            ELSE 'ok'
       END                                   AS flag
FROM rows_all
ORDER BY CASE WHEN entity_table = 'TOTAL' THEN 1 ELSE 0 END, entity_table;
