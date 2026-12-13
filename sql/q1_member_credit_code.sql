-- 巡检项 D01：前一日新增会员企业缺统一社会信用代码 / 代码格式非法数
-- 只读 SELECT；数据源：member_companies（软删除过滤 deleted_at IS NULL）。
-- 基准日 D = current_date - 1（前一日）；如需回看历史，改 CTE p 中的 d。
WITH p AS (
    SELECT (current_date - 1)::date AS d
),
new_co AS (
    SELECT mc.id,
           mc.unified_social_credit_code AS code
    FROM member_companies mc, p
    WHERE mc.deleted_at IS NULL
      AND mc.created_at >= p.d
      AND mc.created_at <  p.d + 1
)
SELECT p.d                                   AS stat_date,
       count(*)                              AS new_companies,
       count(*) FILTER (WHERE code IS NULL OR btrim(code) = '')             AS missing_code,
       count(*) FILTER (WHERE code IS NOT NULL AND btrim(code) <> ''
                          AND code !~ '^[0-9A-HJ-NPQRTUWXY]{18}$')          AS invalid_code
FROM new_co, p
GROUP BY p.d;
