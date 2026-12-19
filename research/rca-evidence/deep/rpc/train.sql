-- Only anonymous operation numbers within a case are cached. No trace IDs leave SQL.
CREATE TEMP TABLE compact AS
WITH raw AS (
 SELECT traceID AS tr, spanID AS sp, parentSpanID AS par, startTime AS ts,
        startTime+duration AS finish, duration AS dur, statusCode,
        lower(serviceName) AS service,
        operationName AS op,
        regexp_matches(operationName,'^(GET|HEAD|PUT|POST|DELETE|PATCH|OPTIONS) /') AS handler,
        count(*) OVER(PARTITION BY traceID, spanID) AS multiplicity
 FROM read_parquet($input)
 WHERE traceID IS NOT NULL AND spanID IS NOT NULL
)
SELECT * FROM raw
WHERE ts>=(CAST($inj AS BIGINT)-660)*1000000 AND ts<(CAST($inj AS BIGINT)+330)*1000000 AND dur>=0
 AND length(service)>0 AND (handler OR op IN ('GET','HEAD','POST','PUT','DELETE','PATCH','OPTIONS'));
-- statement
CREATE TEMP TABLE handlers AS
SELECT row_number() OVER (ORDER BY ts,tr,sp) AS seq, * FROM compact WHERE handler AND multiplicity=1;
-- statement
CREATE TEMP TABLE clients AS
SELECT * FROM compact WHERE NOT handler AND multiplicity=1;
-- statement
CREATE TEMP TABLE preceding AS
SELECT h.seq, c.dur AS client_us, c.service AS src FROM handlers h JOIN clients c
 ON c.tr=h.tr AND c.sp=h.par AND c.service<>h.service
 AND c.op=split_part(h.op,' ',1)
QUALIFY count(*) OVER(PARTITION BY c.tr,c.sp)=1;
-- statement
CREATE TEMP TABLE children AS
WITH pieces AS (
 SELECT h.seq,c.sp AS cid,greatest(h.ts,c.ts) AS lo,least(h.finish,c.finish) AS hi
 FROM handlers h JOIN clients c
 ON c.tr=h.tr AND c.par=h.sp AND h.service=c.service
 WHERE c.ts<h.finish AND c.finish>h.ts
), blocks AS (
 SELECT *, max(hi) OVER (PARTITION BY seq ORDER BY lo,hi,cid ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prev
 FROM pieces
)
SELECT seq, count(*) AS nested, sum(greatest(0, hi-greatest(lo,coalesce(prev,lo))))::BIGINT AS covered
FROM blocks GROUP BY seq;
-- statement
SELECT service, dense_rank() OVER(ORDER BY op) AS rpc, h.ts-CAST($inj AS BIGINT)*1000000 AS offset_us,
  h.dur AS inclusive_us, p.src, p.client_us, h.statusCode IS NOT NULL AS has_status,
  coalesce(x.nested,0) AS nested, coalesce(x.covered,0)::BIGINT AS covered
FROM handlers h LEFT JOIN preceding p USING(seq) LEFT JOIN children x USING(seq)
WHERE h.ts>=(CAST($inj AS BIGINT)-620)*1000000 AND h.ts<(CAST($inj AS BIGINT)+300)*1000000
ORDER BY h.seq;
