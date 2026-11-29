-- Chapter 16: the applications' roles, with their grants (a dump keeps grants; it does not create roles).
SET client_min_messages TO warning;
CREATE ROLE recharge_api LOGIN PASSWORD 'labpass';
CREATE ROLE reports LOGIN PASSWORD 'labpass';
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO recharge_api;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO reports;
