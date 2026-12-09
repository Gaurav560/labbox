-- Route 7's stops. Put here by someone who expected Postgres to run it.
INSERT INTO stops (route, name) VALUES
    ('7', 'Lake Road'),
    ('7', 'Fish Market'),
    ('7', 'Textile Market')
ON CONFLICT (name) DO NOTHING;
