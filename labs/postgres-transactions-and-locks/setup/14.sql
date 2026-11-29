-- Chapter 14: pgstattuple measures dead space exactly.
SET client_min_messages TO warning;
CREATE EXTENSION IF NOT EXISTS pgstattuple;
