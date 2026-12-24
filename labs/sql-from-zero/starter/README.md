# Safar: SQL from zero

Safar is a bus ticket booking app. Its PostgreSQL database runs next to this machine, and `psql` is the program that talks
to it. Type `psql` for a prompt (`\dt` lists the tables, `\d bookings` describes one, `\q` leaves).

Every chapter has its own folder. Write each answer in its file, below the comment lines, and run it in the terminal, at
the `$` prompt:

    cd /workspace/02-asking-for-rows && psql -f q1.sql

(`10-changing-data/agent_list.csv` is not an answer file. Chapter 10 loads it into the database.)

Chapters 9 to 13 change the database. If you want the original data back, run this. It throws away what you changed in the
tables, and leaves your files as they are:

    psql -f /workspace/restore.sql

Reset lab goes further: it starts everything again, your files too.
