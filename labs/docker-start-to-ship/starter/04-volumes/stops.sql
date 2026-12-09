-- Busboard's first table: the stops of route 1. Load it into busdb with:
--   docker exec -i busdb psql -U postgres < stops.sql
CREATE TABLE IF NOT EXISTS stops (
    id    serial PRIMARY KEY,
    route text NOT NULL,
    name  text NOT NULL UNIQUE
);
INSERT INTO stops (route, name) VALUES
    ('1', 'Railway Station'),
    ('1', 'Clock Tower'),
    ('1', 'Old Fort')
ON CONFLICT (name) DO NOTHING;
