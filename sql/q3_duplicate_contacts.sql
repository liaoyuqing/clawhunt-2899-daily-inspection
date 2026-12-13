-- 巡检项 D03：疑似重复联系人数（同一 org_id 内手机号重复）
-- 只读 SELECT；数据源：contacts（软删除过滤 deleted_at IS NULL）。
-- 输出：重复组数、涉及记录数（疑似重复人数）、可合并的多余记录数。
WITH dup AS (
    SELECT c.org_id,
           btrim(c.phone) AS phone,
           count(*)       AS cnt
    FROM contacts c
    WHERE c.deleted_at IS NULL
      AND c.phone IS NOT NULL
      AND btrim(c.phone) <> ''
    GROUP BY c.org_id, btrim(c.phone)
    HAVING count(*) > 1
)
SELECT count(*)                              AS dup_groups,
       coalesce(sum(cnt), 0)                 AS dup_contact_rows,
       coalesce(sum(cnt) - count(*), 0)      AS redundant_rows
FROM dup;
