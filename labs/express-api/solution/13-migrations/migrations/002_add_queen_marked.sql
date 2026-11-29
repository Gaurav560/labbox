-- 002: keepers mark their queens with a dot of paint, so they can find them and know their age.
ALTER TABLE hives ADD COLUMN queen_marked boolean NOT NULL DEFAULT false;
