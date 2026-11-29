-- Chapter 16: run this in each database to compare them:  psql -d gridpay -f compare.sql   psql -d gridpay_restore -f compare.sql
SELECT (SELECT count(*) FROM circles)   AS circles,
       (SELECT count(*) FROM consumers) AS consumers,
       (SELECT count(*) FROM meters)    AS meters,
       (SELECT count(*) FROM recharges) AS recharges,
       (SELECT count(*) FROM wallets)   AS wallets,
       (SELECT sum(balance_paise) FROM wallets) AS money_paise;
