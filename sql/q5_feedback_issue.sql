-- 巡检项 Q01/Q02/Q03/Q04：反馈与问题单四项指标（一行一指标，便于填巡检表）
-- 只读 SELECT；数据源：feedback、issue_tickets（均过滤 deleted_at IS NULL）。
-- 响应时限：P0 15 分钟、P1 30 分钟；超时未响应 = 未填写首次响应时间且已超时限。
WITH p AS (
    SELECT (current_date - 1)::date AS d
),
fb_new AS (
    SELECT count(*) AS n
    FROM feedback f, p
    WHERE f.deleted_at IS NULL
      AND f.created_at >= p.d
      AND f.created_at <  p.d + 1
),
fb_new_2d AS (
    SELECT count(*) AS n
    FROM feedback f, p
    WHERE f.deleted_at IS NULL
      AND f.created_at >= p.d - 1
      AND f.created_at <  p.d
),
fb_unclassified AS (
    SELECT count(*) AS n
    FROM feedback f
    WHERE f.deleted_at IS NULL
      AND f.severity IS NULL
      AND f.status <> 'closed'
),
issues_overdue AS (
    SELECT count(*) AS n
    FROM issue_tickets t
    WHERE t.deleted_at IS NULL
      AND t.status <> 'closed'
      AND t.first_response_at IS NULL
      AND t.severity IN ('P0', 'P1')
      AND ((t.severity = 'P0' AND t.created_at < now() - interval '15 minutes')
        OR (t.severity = 'P1' AND t.created_at < now() - interval '30 minutes'))
),
close_rate AS (
    SELECT round(100.0 * count(*) FILTER (WHERE t.status = 'closed')
                 / greatest(count(*), 1), 1) AS pct
    FROM issue_tickets t, p
    WHERE t.deleted_at IS NULL
      AND t.created_at >= p.d - 6
      AND t.created_at <  p.d + 1
)
SELECT metric, value, unit FROM (
    SELECT 'feedback_new_yesterday' AS metric, fb_new.n::numeric AS value, 'rows' AS unit FROM fb_new
    UNION ALL SELECT 'feedback_new_2d_ago', fb_new_2d.n::numeric, 'rows' FROM fb_new_2d
    UNION ALL SELECT 'feedback_unclassified', fb_unclassified.n::numeric, 'rows' FROM fb_unclassified
    UNION ALL SELECT 'issue_overdue_p0_p1', issues_overdue.n::numeric, 'tickets' FROM issues_overdue
    UNION ALL SELECT 'issue_close_rate_7d', close_rate.pct, 'percent' FROM close_rate
) m;
