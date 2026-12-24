# Chapter 20: the 2 a.m. incident

02:04. Two alerts at once: recharges for one meter time out, and the History tab's queries are hundreds of times slower
than yesterday.

- `fix.sql` ends the forgotten transaction and builds the History tab's index concurrently.
- `prevent.sql` sets the two timeouts.
- `report.md` is the incident report.
