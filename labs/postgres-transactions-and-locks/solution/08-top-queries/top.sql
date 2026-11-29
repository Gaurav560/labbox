-- Chapter 8: where does the server's time go? Run it from this folder with:  psql -f top.sql
SELECT calls,
       round(total_exec_time)                                              AS total_ms,
       round(mean_exec_time::numeric, 3)                                   AS mean_ms,
       round((100 * total_exec_time / sum(total_exec_time) OVER ())::numeric, 1) AS share,
       left(query, 60)                                                     AS query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 5;
