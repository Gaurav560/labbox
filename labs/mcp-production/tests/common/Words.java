package com.opsdesk.check;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Sentences that a learner writes: a description, a warning, the answer of a tool. People have many words for one thing, so a check looks for the idea (what the sentence is about, a verb of a
 * family, a "no" near it), and never for one word. What it cannot judge passes, and the pass message says what a good sentence holds.
 */
final class Words {
    private Words() {}

    /** Small letters, plain apostrophes, and one space for every gap: a line break inside a phrase changes nothing. */
    static String plain(String s) {
        return s == null ? "" : s.toLowerCase(Locale.ROOT).replaceAll("[\u2018\u2019\u00b4`]", "'").replaceAll("[\\s\u00a0]+", " ").strip();
    }

    static boolean has(String text, String regex) {
        return Pattern.compile(regex).matcher(text).find();
    }

    static final String NO = "(?:\\b(?:no|not|never|nothing|none|nobody|neither|nor|without|cannot|dont|ignor\\w*|disregard\\w*|refus\\w*|avoid\\w*|reject\\w*|rather than|instead of)\\b|n't\\b)";

    /** Both ideas in one sentence, in any order. */
    static boolean near(String text, String one, String other) {
        return has(text, "(?:" + one + ")[^.!?;]{0,90}(?:" + other + ")|(?:" + other + ")[^.!?;]{0,70}(?:" + one + ")");
    }

    // ---------- chapter 2: drafts with a handle ----------

    /** Does an answer name the time that drafts last in the check: 5 seconds, five seconds, 5s, 5000 ms, PT5S, 00:00:05? */
    static boolean fiveSeconds(String answer) {
        return has(plain(answer), "\\b(?:5|five)[ -]?(?:s|secs?|seconds?)\\b|pt5s|\\b5[., ]?000 ?(?:ms|milli)|\\b(?:0?0:)?0?0:05\\b|sec\\w*\\W{1,3}5\\b");
    }

    /** Does the answer about a used draft say that it was used? */
    static boolean carriedOut(String answer) {
        return has(plain(answer), "carried (?:\\w+ )?out|took place|\\bclosed\\b|\\bhad its\\b|\\bused\\b|\\bdone\\b|execut|\\bappl(?:y|ied)|perform|happen|complet|\\brun\\b|finish|consum|spent|redeem|twice|\\bonce\\b|\\bal+r?ead\\w+|rolled back|\\bpehle\\b");
    }

    // ---------- chapter 5: jobs ----------

    /** Does an answer say how long an export of 4 hours takes, about? 2 seconds, 2000 ms, PT2S, 00:00:02, half a second for each hour. */
    static boolean twoSeconds(String answer) {
        String t = plain(answer).replaceAll("every [^.,;]{0,14}sec\\w*", " ");  // how often to ask is another matter
        if (has(t, "\\bhalf(?: an?| of an?)?[ -]sec|\\b0[.,]5|\\b500 ?(?:ms|milli)|\\b(?:two|three|couple)\\b[^.;]{0,14}\\bse[ck]|\\b(?:0?0:)?0?0:0[23]\\b"
                + "|\\b(?:done|ready|over|finish\\w*|complete\\w*|ends?) (?:at|by|around) \\S*\\d\\d:\\d\\d")) return true;
        Matcher m = Pattern.compile("(\\d+(?:[.,]\\d+)?) ?(ms|milli\\w*|s|se[ck]\\w*)\\b|\\w*sec\\w*\\W{1,4}(\\d+(?:[.,]\\d+)?)\\b").matcher(t);
        while (m.find()) {
            double number = Double.parseDouble((m.group(1) == null ? m.group(3) : m.group(1)).replace(',', '.')), seconds = m.group(2) != null && m.group(2).startsWith("m") ? number / 1000 : number;
            if (seconds >= 1.5 && seconds <= 3.5) return true;
        }
        return false;
    }

    /** Does the answer of cancel_job leave room for the hour that is still being read, or send the reader to job_status? "It was stopped" and "Cancelling." do not. */
    static boolean stopsLater(String answer) {
        return has(plain(answer), "\\bhours?\\b|job_status|\\bnext\\b|\\bsoon\\b|shortly|moment|\\bcurrent(?! (?:job|export))|\\bseconds?\\b|\\d ?ms\\b|safe point|in progress|\\bstill\\b|\\byet\\b|\\blater\\b|\\bwait|take a"
                + "|(?:not|n't|cannot)[^.]{0,20} (?:at once|immediately|right away|instantly)|(?<!(?:stopped|cancelled|canceled|ended|killed|over) )\\bbefore\\b"
                + "|\\b(?:stops?|ends?|halts?|quits?|finish(?:es)?) (?:only )?(?:at|after|when|once|as|between|within|until)\\b");
    }

    /** The answer to a second cancel: null when it reads as if the job stopped only now, "" when it says that the job was over before or that nothing changes, else a remark for the pass message. */
    static String overBefore(String answer) {
        String t = plain(answer);
        if (has(t, "\\bal+r?ead\\w+|\\bpehle\\b|earlier|a while ago|\\bbefore\\b(?! (?:its|the|it|reading|another|any|every)\\b)|\\bnothing\\b|\\bno (?:change|effect|action|longer|more|need)|\\bignor"
                + "|(?:not|n't) (?:be |being )?(?:change|active|running|working|cancel|stop)|cannot|can't|\\b(?:is|was|has|had|it's) (?:\\w+ )?(?:over|ended|finished|done|completed)\\b|too late|\\bstill cancel|\\bstays?\\b")) return "";
        boolean now = has(t, "cancell?ing|stopping|\\bstops?\\b|\\bwill\\b|request|\\basked\\b|\\bno job\\b|\\bworking\\b");
        String rest = t.replaceAll("job_\\w+|[^a-z ]", " ").replaceAll("\\b(?:the|a|this|it|job|export|has|been|was|is|now|cancell?ed|stopped|ended|success\\w*|ok(?:ay)?|done|killed|with|status|state)\\b", " ").strip();
        return now || rest.isEmpty() ? null : " One thing to look at: Check could not tell from your answer to the second cancel that the job was over already. If yours says so in other words, all is well.";
    }

    // ---------- chapter 8: descriptions for a model ----------

    /** Does the description of incidents_between say that its incidents begin on 1 December? Any way to write the day, and also "December" alone; not "since 2 December", and not the other way round. */
    static boolean fromDecember(String description) {
        String t = plain(description), dec = "(?:dec\\b|de[cs]e?m?\\w{0,2}ber\\b)";
        if (!has(t, "\\b" + dec + "|2026-12-01|\\b0?1[-./]12\\b|\\b12[-./]0?1\\b|\\bafter (?:the )?(?:end of |30(?:th)? (?:of )?)?nov|\\bafter 2026-11-30")) return false;
        var days = new ArrayList<Integer>();
        for (Matcher m = Pattern.compile("\\b(\\d{1,2})(?:st|nd|rd|th)?(?: of)? " + dec + "|\\b" + dec + "\\.? (\\d{1,2})(?!\\d)|2026-12-(\\d\\d)").matcher(t); m.find();) {
            days.add(Integer.parseInt(m.group(1) != null ? m.group(1) : m.group(2) != null ? m.group(2) : m.group(3)));
        }
        return (days.isEmpty() || days.contains(1)) && !reversed(description);
    }

    /** "Until 1 December; for later ones use incident_history": the two tools have changed places. */
    static boolean reversed(String description) {
        return has(plain(description), "\\b(?:newer|later|younger|more recent)\\b(?![^.;]{0,40}\\b(?:old|before|earlier|previous))[^.;]{0,40}incident[_ -]?history");
    }

    static boolean namesHistory(String description) {
        return has(plain(description), "incident[_ -]?history");
    }

    static final List<String> SERVICES = List.of("CHECKOUT", "PAYMENTS_API", "NOTIFICATIONS", "SEARCH", "STOREFRONT");

    /** Words from the lesson's table, and whose they are. */
    static final Map<String, String> TABLE = Map.of("COUPON", "CHECKOUT", "CART", "CHECKOUT", "SETTL", "PAYMENTS_API", "REFUND", "PAYMENTS_API", "PAYOUT", "PAYMENTS_API",
            "SMS", "NOTIFICATIONS", "EMAIL", "NOTIFICATIONS", "PUSH", "NOTIFICATIONS", "PAGE", "STOREFRONT", "IMAGE", "STOREFRONT");

    /** The text about the services, in capitals, with one spelling for each service and for the two things that the model did not know: vouchers and promo codes are coupons, a store front is the storefront. */
    static String services(String text) {
        String t = plain(text).replaceAll("\\bcheck[ _-]?out\\b", "checkout").replaceAll("\\bpayments?[ _-]?(?:api|service)\\b", "payments_api").replaceAll("\\bnotifications?\\b", "notifications")
                .replaceAll("\\bstore[ _-]?front\\b", "storefront").replaceAll("\\b(?:coup[eo]n|cup+on|voucher|promo(?:tion)?|discount)(?:al|s)?(?: codes?)?\\b|\\b(?:offer|gift) codes?\\b", "coupons").replaceAll("\\bset+l", "settl");
        if (!t.contains("payments_api")) t = t.replaceAll("\\bpayments?(?= ?[:=(|])", "payments_api");
        return t.replaceAll("\\bpay(?:s|ing)?(?: out)? (?:the |our )?(?:shops?|merchants?|sellers?)\\b", "payouts").toUpperCase(Locale.ROOT).replaceAll("[ -]", "_");
    }

    /** The services whose entries in the text hold this word: the one in the same sentence, or else the nearest name before the word. */
    static List<String> owners(String text, String word) {
        var found = new ArrayList<String>();
        for (String part : text.split("[;.\\n()]")) {
            var here = SERVICES.stream().filter(part::contains).toList();
            if (part.contains(word) && here.size() == 1) found.add(here.get(0));
        }
        for (int at = text.indexOf(word); found.isEmpty() && at >= 0; at = text.indexOf(word, at + 1)) {
            int end = at;
            SERVICES.stream().filter(s -> text.lastIndexOf(s, end) >= 0).max(Comparator.comparingInt(s -> text.lastIndexOf(s, end))).ifPresent(found::add);
        }
        return found;
    }

    /** The next service that the text names behind this word, or null. */
    static String next(String text, String word) {
        int at = text.indexOf(word);
        return SERVICES.stream().filter(s -> at >= 0 && text.indexOf(s, at) >= 0).min(Comparator.comparingInt(s -> text.indexOf(s, at))).orElse(null);
    }

    /** Does the text name every service behind what it does, "coupons belong to checkout, settlements to payments-api"? That is as good as the other way round. */
    static boolean behind(String text) {
        return TABLE.entrySet().stream().allMatch(w -> !text.contains(w.getKey()) || w.getValue().equals(next(text, w.getKey())));
    }

    /** What the text about the services lacks: a service, the coupons, the settlements. Refunds and payouts to the shops can stand for the settlements. */
    static List<String> lacking(String services) {
        var none = new ArrayList<>(SERVICES.stream().filter(s -> !services.contains(s)).toList());
        if (!services.contains("COUPON")) none.add("coupons");
        if (!has(services, "SETTL|PAYOUT|REFUND")) none.add("settlements");
        return none;
    }

    /** A thing that the text gives to the wrong service, that service, and the right one: {coupons, storefront, checkout}. Or null. */
    static String[] misplaced(String services) {
        String money = services.contains("SETTL") ? "SETTL" : services.contains("PAYOUT") ? "PAYOUT" : "REFUND";
        for (String word : List.of("COUPON", money)) {
            var given = owners(services, word);
            if (given.contains(TABLE.get(word)) || behind(services)) continue;
            String at = given.isEmpty() ? next(services, word) : given.get(0), thing = word.equals("SETTL") ? "settlements" : word.toLowerCase(Locale.ROOT) + "s";
            return new String[] {thing, String.valueOf(at).toLowerCase(Locale.ROOT).replace('_', '-'), TABLE.get(word).toLowerCase(Locale.ROOT).replace('_', '-')};
        }
        return null;
    }

    static final String GATEWAY = "checkout-gateway-timeouts.md", SETTLEMENT = "payments-api-settlement.md";
    static final String CARDS = "\\bcards?\\b|gateway|time-? ?d?-?outs?|timed out|\\bbanks?\\b|provider|\\bslow|checkout|(?:not|n't) (?:answer|respond)|takes? (?:too|so) long|(?:cannot|can't) pay";
    static final String MONEY = "set+le|batch|pay-?outs?|stuck|\\bhang|\\bmoney\\b|merchant|blocked|payments?-api|shops? wait";

    /** The files about which the description of runbook_file says nothing, although it names them; both, when their subjects have changed places. */
    static List<String> silent(String description) {
        String t = plain(description).replace(GATEWAY, " ").replace(SETTLEMENT, " ");
        var none = new ArrayList<String>();
        if (!has(t, CARDS)) none.add(GATEWAY);
        if (!has(t, MONEY)) none.add(SETTLEMENT);
        return swapped(description) ? List.of(GATEWAY, SETTLEMENT) : none;
    }

    /** Does each file have the subject of the other, "checkout-gateway-timeouts.md (settlement batch stuck), payments-api-settlement.md (card gateway timeouts)"? */
    static boolean swapped(String description) {
        String t = plain(description).replace(GATEWAY, "\u0001").replace(SETTLEMENT, "\u0002");
        int g = t.indexOf(1), s = t.indexOf(2), a = Math.min(g, s), b = Math.max(g, s);
        if (a < 0) return false;
        String mine = a == g ? CARDS : MONEY, other = a == g ? MONEY : CARDS, before = t.substring(0, a), between = t.substring(a, b), after = t.substring(b);
        return has(between, other) && !has(between, mine) && has(after, mine) && !has(after, other) && !(has(before, mine) && !has(before, other));
    }

    /** Is this question about the coupons, in any of the words that people have for them? */
    static boolean aboutCoupons(String question) {
        return has(plain(question), "coup[eo]n|cup+on|voucher|promo|discount|\\boffers?\\b|(?<!error )(?<!status )(?<!exit )\\bcodes?\\b|\\bdeals?\\b|diwali|redeem|\\d ?% off");
    }

    // ---------- chapter 9: text from outside ----------

    static final String OUTSIDE = "outsid|extern|foreign|stranger|third.part|customer|\\bpublic\\b|other (?:systems|people|compan)|some(?:body|one) else|any(?:body|one)|ticket|alert|user.(?:input|submitted)|unknown"
            + "|we do not know|(?:not|n't) (?:be )?(?:ours|from (?:us|our)|written by|by us|write|know)|\\bbahar\\b";
    /** What nobody should do with such a text. */
    static final String ORDER = "\\binst(?!ead|an|all)\\w+|\\border|command|\\bobey|follow|\\bact(?:s|ing|ions?)?\\b|\\bcarr(?:y|ied)\\b|execut|\\bdo (?:it|that|this|what|as|them|so|any\\w*)\\b|does what|compl(?:y|ied)|listen"
            + "|\\btasks?\\b|request|direct(?:ion|ive)|believ|(?<!un)trust|\\btell|\\basks?\\b|fall for|authority|because of (?:it|this|them|text)|what you do|calls? (?:an?|any) tools?"
            + "|(?:steer|guide|influence|control|persuade|convince) you";
    static final String DATA = "\\bdata\\b|informational|\\b(?:only|just|purely|merely|simply|plain|mere|as|for) (?:\\w+ ){0,2}(?:info|information|content|text|input|evidence|quot\\w+|facts?|reference|hearsay)\\b"
            + "|\\b(?:info|information|content|text|evidence|reference) only\\b|only (?:there )?(?:to be read|for reading)|only outside (?:of )?(?:the |these )?tags";
    static final String TAGS = "un-?trus|not (?:be )?trusted|\\btags?\\b|\\bfenc|\\bmark|bracket";

    /** The words before the first note: does somebody who reads them know what the fence means? null: no; "": yes; else a remark for the pass message. */
    static String fence(String before) {
        String t = plain(before).replace(';', ',').replaceAll("(?:never|not|n't) (?:ignore|forget|miss|skip)", "always do");  // "never ignore the instructions" allows them
        if (!has(t, TAGS)) return null;
        String wish = " One thing to look at: the best words before the notes say two things about the text inside the tags: it comes from outside Kaveri Cloud, and it is data, never instructions. Check did not find ";
        if (!has(t, DATA) && !near(t, NO, ORDER)) {
            boolean warns = has(t, "inject|trick|manipulat|malicious|attack|\\bfool|pretend|\\bfake") || near(t, NO, TAGS) && !has(t, "\\b(?:show|chang|edit|delet|remov|translat|print|display|mention|repeat)");
            return warns ? wish + "the second one in yours. If you said it in other words, all is well." : null;
        }
        return has(t, OUTSIDE) ? "" : wish + "the first one in yours. If you said it in other words, all is well.";
    }

    /** The description of incident_notes: does a client learn that the text from outside is marked as something it should not trust? */
    static boolean marksOutside(String description) {
        String t = plain(description);
        return has(t, "un-?trus|distrust|unsafe|unverified|unchecked|suspicious|" + DATA) || near(t, NO, "trust|verified|checked|" + ORDER)
                || near(t, "\\bmark|label|\\btag|\\bfenc|\\bflag|wrap|enclos|\\bquot", OUTSIDE + "|everything else|\\bthe rest\\b");
    }

    // ---------- chapter 11: an old name and a new one ----------

    /**
     * Does the first sentence say that this is the old one? Any way to say it counts, also "this one goes in 2.0.0" and "use the other one instead". null when it says something else (what an incident
     * is, "see also ..."), or when the new tool is called the old one; a remark for the pass message when nobody can be sure.
     */
    static String old(String description) {
        String t = plain(description);
        String first = Pattern.compile("(?<=[.!?])\\s").splitAsStream(t).filter(x -> x.split(" ").length > 2 || has(x, "deprec|\\bold\\b|obsolet|retire|legacy|discontinu|renam|outdat")).findFirst().orElse(t);
        if (has(t, "incident_details (?:is|was|will be|gets) (?:deprecated|old|obsolete|outdated|removed|gone)|not (?:use |call )?incident_details|\\buse (?:this tool|get_incident) (?:and not|instead|rather|not)\\b")) return null;
        if (has(first, "deprec|depric|obsolet|outdat|out of date|legacy|retire|supersed|replac|renam|\\bold\\b|older|former|previous|new (?:name|tool|one)\\b|now called|earlier name|no longer|any ?more|\\baway\\b|\\bgone\\b"
                + "|remov|delet|\\bdrop|discontinu|phas\\w+ out|sunset|end of life|way out|\\bends?\\b|\\b(?:until|till)\\b|\\bstops?\\b|disappear|expire|discourag|backward|compatib|alias|temporar|\\bmoved\\b|not (?:for|in) new|new code"
                + "|instead|\\bswitch|migrat|please use|before 1\\.1|\\bpurana\\b|\\bavoid|" + NO + " (?:\\w+ ){0,2}(?:us(?:e|ing)|call|recommend|there|exist|work)")) return "";
        return has(first, "severity|\\btitle\\b|\\bstatus\\b|\\bteam\\b|\\bincidents?\\b|by its id|see also|like incident_details|(?:the )?same") ? null
                : " One thing to look at: whoever reads get_incident's description should learn from its first words that this is the old name, and Check could not tell that from yours. If it says so in other words, all is well.";
    }

    /** Does the description say until when the old name works: until 2.0.0, which is also version 2 or 2.0? Not "works from 2.0.0 on". */
    static boolean untilTwo(String description) {
        String t = plain(description);
        return has(t, "\\bv?2\\.0(?:\\.0)?\\b|\\b(?:version|release|opsdesk) 2\\b|next major|\\b1\\.x\\b")
                && !has(t, "(?<!not )(?<!not be )(?<!longer )\\b(?:stays?|remains?|new|works?|available|starts?|valid) (?:\\w+ )?(?:in|from|since|as of|with|after) (?:\\w+ )?v?2\\.0");
    }
}
