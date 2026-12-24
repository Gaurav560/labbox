package com.opsdesk;

import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Component;

/**
 * What happened during each incident, minute by minute: alerts, notes, decisions. Key entries are the ones a
 * person needs for a summary; the rest (mostly repeated alerts) is detail.
 */
@Component
public class TimelineStore {

    /** The most characters a detailed answer may hold (about 1,000 tokens). */
    public static final int BUDGET = 4000;

    public record Entry(String time, String text, boolean key) {
        public String line() {
            return time + " " + text;
        }
    }

    private final Map<String, List<Entry>> timelines = Map.of(
            "INC-2041", inc2041(),
            "INC-2038", inc2038(),
            "INC-2043", List.of(
                    new Entry("10:40", "Opened by the growth team: coupon DIWALI10 rejected on the mobile app.", true),
                    new Entry("10:52", "Acknowledged by the growth on-call engineer.", true),
                    new Entry("11:10", "Note: the web checkout accepts the same coupon; only app 7.3.1 is affected.", false),
                    new Entry("11:35", "Cause found: app 7.3.1 sends coupon codes in lower case.", true)),
            "INC-2044", List.of(
                    new Entry("11:05", "Opened by a shop owner's report: search shows yesterday's prices.", true),
                    new Entry("11:20", "Note: the nightly price sync finished at 06:40, three hours late.", false),
                    new Entry("11:31", "Search index rebuild started; about 40 minutes.", true),
                    new Entry("12:15", "Prices correct for 70% of products; rebuild still running.", false)),
            "INC-2030", List.of(
                    new Entry("18:22", "Opened by an alert: order SMS delayed by up to 20 minutes.", true),
                    new Entry("18:40", "SMS provider confirms congestion on one route.", false),
                    new Entry("19:05", "Traffic moved to the second provider; delays back under 1 minute.", true),
                    new Entry("19:30", "Resolved.", true)),
            "INC-2036", List.of(
                    new Entry("19:48", "Opened by an alert: shop pages above 3 seconds at the 95th percentile.", true),
                    new Entry("20:02", "Two more storefront servers added.", true),
                    new Entry("20:30", "Page times back to 0.8 seconds. Resolved.", true)));

    private static List<Entry> inc2041() {
        var notes = Map.of(
                "09:12", new Entry("09:12", "Opened by an alert: card payment timeouts above 2% on checkout.", true),
                "09:18", new Entry("09:18", "The payments on-call engineer starts to look into it.", true),
                "09:31", new Entry("09:31", "Note: only the Mumbai bank gateway times out; the other gateways are fine.", false),
                "09:47", new Entry("09:47", "Suspected cause: checkout v413 lowered the gateway connection pool from 200 to 50.", true),
                "10:05", new Entry("10:05", "Rollback of checkout to v412 proposed; waiting for the change freeze owner.", true),
                "11:30", new Entry("11:30", "Note: shops in Mysuru and Hubballi report failed payments on the support line.", false),
                "13:00", new Entry("13:00", "Update for leadership: about 4% of card payments fail; no data lost; rollback pending approval.", true));
        var out = new ArrayList<Entry>();
        double[] rates = {4.1, 4.6, 4.3, 3.9, 3.8, 4.0, 3.7, 3.9, 3.8, 3.6};
        int n = 0;
        for (var t = LocalTime.of(9, 12); !t.isAfter(LocalTime.of(15, 58)); t = t.plusMinutes(1)) {
            String hhmm = t.toString();
            if (notes.containsKey(hhmm)) {
                out.add(notes.get(hhmm));
            }
            if (t.getMinute() % 2 == 0 && t.isAfter(LocalTime.of(9, 12))) {
                out.add(new Entry(hhmm, "Alert: " + rates[n++ % rates.length]
                        + "% of card payments timed out in the last 2 minutes (threshold 2%).", false));
            }
        }
        return List.copyOf(out);
    }

    private static List<Entry> inc2038() {
        var out = new ArrayList<Entry>();
        out.add(new Entry("02:07", "Opened by an alert: the settlement batch has not finished.", true));
        out.add(new Entry("02:15", "The payments on-call engineer starts to look into it.", true));
        int waiting = 1284;
        for (var t = LocalTime.of(2, 20); !t.isAfter(LocalTime.of(15, 55)); t = t.plusMinutes(5)) {
            if (t.equals(LocalTime.of(3, 0))) {
                out.add(new Entry("03:00", "Paged the bank's operations desk: their settlement API answers 503.", true));
            }
            if (t.equals(LocalTime.of(9, 30))) {
                out.add(new Entry("09:30", "Shops told by email that payouts are late; no money is lost.", true));
            }
            waiting += 3;
            out.add(new Entry(t.toString(), "Alert: settlement batch still running; " + waiting + " payouts waiting.", false));
        }
        return List.copyOf(out);
    }

    /** One incident's timeline, oldest first (empty for an unknown incident). */
    public List<Entry> timeline(String incidentId) {
        return timelines.getOrDefault(incidentId, List.of());
    }
}
