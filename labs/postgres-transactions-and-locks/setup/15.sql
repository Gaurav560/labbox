-- Chapter 15: the applications' roles. The report tool connects as reports, the recharge API as recharge_api.
SET client_min_messages TO warning;
CREATE ROLE recharge_api LOGIN PASSWORD 'labpass';
CREATE ROLE reports LOGIN PASSWORD 'labpass';
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO recharge_api;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO recharge_api;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO reports;
