-- $input holds immutable RCAEval spans, CAST($inj AS BIGINT) is the injection timestamp, in seconds.
-- All times below in microseconds. Never export trace IDs.
CREATE TEMP TABLE compact AS
WITH raw AS (
 SELECT traceID AS tr, spanID AS sp, parentSpanID AS par, startTime AS ts,
        startTime+duration AS finish, duration AS dur, coalesce(statusCode,0)>0 AS failed,
        CASE WHEN serviceName='frontendservice' THEN 'frontend' ELSE lower(serviceName) END AS src,
        lower(regexp_extract(operationName, 'hipstershop[.]([a-zA-Z0-9]+)/', 1)) AS dst,
        methodName AS rpc,
        count(*) OVER(PARTITION BY traceID, spanID) AS multiplicity
 FROM read_parquet($input)
 WHERE traceID IS NOT NULL AND spanID IS NOT NULL
)
SELECT * FROM raw
WHERE ts>=(CAST($inj AS BIGINT)-660)*1000000 AND ts<(CAST($inj AS BIGINT)+330)*1000000 AND dur>=0
 AND length(dst)>0 AND rpc IS NOT NULL;
-- statement
CREATE TEMP TABLE clients AS
SELECT row_number() OVER (ORDER BY ts,tr,sp) AS seq, * FROM compact WHERE src<>dst AND multiplicity=1;
-- statement
CREATE TEMP TABLE servers AS
SELECT a.seq, b.tr, b.sp, b.src,b.ts,b.finish,b.dur,b.failed
FROM clients a JOIN compact b
 ON a.tr=b.tr AND a.sp=b.par AND a.dst=b.src AND b.src=b.dst
 AND a.rpc=b.rpc AND b.multiplicity=1
QUALIFY count(*) OVER (PARTITION BY a.seq)=1;
-- statement
CREATE TEMP TABLE children AS
WITH child AS (
 SELECT b.seq, c.seq AS cseq, c.failed, greatest(b.ts,c.ts) AS lo,least(b.finish,c.finish) AS hi
 FROM servers b JOIN clients c ON b.tr=c.tr AND b.sp=c.par AND b.src=c.src
), blocks AS (
 SELECT *, max(hi) OVER (PARTITION BY seq ORDER BY lo,hi,cseq ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prev
 FROM child
)
SELECT seq, count(*) AS nested, bool_or(failed) AS child_error, sum(greatest(0, hi-greatest(lo,coalesce(prev,lo))))::BIGINT AS covered
FROM blocks GROUP BY seq;
-- statement
SELECT src,dst,rpc,c.ts-CAST($inj AS BIGINT)*1000000 AS offset_us, c.dur AS inclusive_us,
  c.failed, b.dur AS server_us, b.failed AS server_error,
  coalesce(x.nested,0) AS nested, coalesce(x.child_error,false) AS child_error,
  coalesce(x.covered,0)::BIGINT AS covered
FROM clients c LEFT JOIN (SELECT seq,dur,failed FROM servers) b USING(seq) LEFT JOIN children x USING(seq)
WHERE c.ts>=(CAST($inj AS BIGINT)-620)*1000000 AND c.ts<(CAST($inj AS BIGINT)+300)*1000000
ORDER BY c.seq;
