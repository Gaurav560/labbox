-- reviews (task reviews_table): create the table reviews, for passengers' reviews of their trips, with these
--   columns and rules:
--   id          a whole number, filled in by the database; the primary key
--   booking_id  a whole number, always there; must be a real booking
--   stars       a whole number, always there; from 1 to 5
--   comment     a text, optional
--   created_at  a day and a time, always there; the current time when none is given
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/09-tables-and-constraints && psql -f reviews.sql

CREATE TABLE reviews (
  id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  booking_id integer NOT NULL REFERENCES bookings(id),
  stars      integer NOT NULL CHECK (stars BETWEEN 1 AND 5),
  comment    text,
  created_at timestamp NOT NULL DEFAULT now()
);
