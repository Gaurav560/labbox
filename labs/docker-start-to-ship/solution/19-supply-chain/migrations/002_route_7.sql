-- Migration 002: route 7's stops. Safe to run again: existing stops are left alone.
INSERT INTO stops (route, name) VALUES
    ('7', 'Lake Road'),
    ('7', 'Fish Market'),
    ('7', 'Textile Market')
ON CONFLICT (name) DO NOTHING;
