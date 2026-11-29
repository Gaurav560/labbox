# Chapter 16: backups you have tested

    pg_dump --format=custom --file=gridpay.dump gridpay
    createdb gridpay_restore
    pg_restore --jobs=2 --dbname=gridpay_restore gridpay.dump
    psql -d gridpay -f compare.sql; psql -d gridpay_restore -f compare.sql
