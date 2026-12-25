package com.opsdesk.check;

import java.util.Arrays;
import java.util.Locale;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

/**
 * Sentences that a learner writes: instructions, a description, an error, a note. People have many words for one thing, so a check looks for the idea (what the sentence is about, a verb of a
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

    static final String NO = "(?:\\b(?:no|not|never|nothing|none|nobody|neither|nor|without|cannot|dont|avoid\\w*|refrain\\w*|rather than|better than|instead of|nahi|mat|forbidden|prohibited)\\b|n't\\b)";

    /** Both ideas in one sentence, the first one before the other. */
    static boolean then(String text, String one, String other) {
        return has(text, "(?:" + one + ")[^.!?;]{0,80}(?:" + other + ")");
    }

    /** The words of a text that are left when these are taken out, and every number: what is left says something that Check may not understand. */
    static String left(String text, String ordinary) {
        return text.replaceAll("[^a-z ]", " ").replaceAll("\\b(?:a|an|the|this|that|these|those|is|are|was|were|be|been|has|have|had|of|to|for|on|in|at|by|with|and|or|it|its|you|your|we|i|" + ordinary + ")\\b", " ").replaceAll(" +", " ").strip();
    }

    // ---------- chapter 1: what the server is for ----------

    /** Do the instructions say what Opsdesk is for? Incidents, outages, what is broken: any word for them, also with a typing mistake. */
    static boolean aboutIncidents(String instructions) {
        return has(plain(instructions), "\\bin[cs]id|outage|disrupt|broken|\\bdown\\b|\\bfail|problem|trouble|(?:not|n't|cannot|can't) (?:work|take|pay)|going wrong|goes wrong|(?:is|was) wrong");
    }

    // ---------- chapter 3: an error about a date ----------

    /** Does the error name the argument? "to" is also an ordinary word: "it has to be a date" names nothing. */
    static boolean names(String error, String argument) {
        return has(plain(error), "(?<![a-z])" + argument + "(?![a-z])" + (argument.equals("to") ? "(?! (?:be|use|send|read|write|have|give|parse|correct|look|swap|get|make|do|a|an|the|this|that|your|you|today)\\b)(?<!(?:has|have|had|need|needs|want|try|due) to)" : ""));
    }

    /** Does the error show how a date is written? The error comes without the value that was sent. */
    static boolean showsFormat(String error) {
        String t = plain(error), date = "\\d{4}-\\d{2}-\\d{2}", word = "like|such as|e\\. ?g\\.|example|instance|written|format|\\bform\\b|\\blooks?\\b|exactly|\\bway\\b|\\bright\\b|pattern|correct";
        return Pattern.compile(date).matcher(t).results().count() > 1 || has(t, "(?:year|y{2,4})\\W{0,3}(?:month|m{2})\\W{0,3}(?:day|d{2})|\\biso\\b|%y-%m-%d")
                || has(t, "(?:" + word + ")[^.]{0,40}" + date + "|" + date + "[^.]{0,40}(?:" + word + ")|" + date + "\\W[^.]{0,40}written");
    }

    // ---------- chapter 4: a write that must not be repeated ----------

    static final String CALL = "(?:calls?|called|calling|us(?:e|ed|es|ing)|runs?|running|times?|invocations?|executions?|requests?|retr(?:y|ies|ied|ying)|repetitions?|clicks?|rollbacks?)";

    /** Does the description say what a second call does? "" for yes, a remark for the pass message when it only speaks of calls, null for nothing about it, or the opposite. */
    static String repeats(String description) {
        String t = plain(description), more = "\\bback\\b|versions?|further|older|\\bsteps?\\b|new rollback|fresh rollback|undo|release|not ignored|does the same|continue|goes on";
        if (has(t, "(?<!not )(?<!n't )(?<!no )(?<!never )\\bidempotent|(?:again|twice|repeat\\w*)[^.!?;]{0,20} (?:changes|does|has) (?:nothing|no)\\b|(?<!not )(?<!n't )(?<!never )safe to (?:call|repeat|retry|use)|as often as")) return null;
        if (then(t, "\\b(?:each|every|any|another|one more|second|next|further|more|new|two|three|2|3|several|multiple|repeated|consecutive|successive|duplicate|har) (?:\\w+ ){0,2}" + CALL + "\\b", more)
                || then(t, "\\bwhenever\\b", CALL + "\\b") || then(t, "\\ba (?:call|retry)\\b", more) || then(t, "\\bfirst (?:call|one|time)\\b", "\\bsecond\\b")
                || then(t, more, "\\b(?:each|every|two|three|2|3|several|multiple|repeated) (?:\\w+ ){0,2}" + CALL + "\\b")
                || has(t, "\\b(?:call|us|run|invok|execut|do)\\w*(?: \\w+){0,4} (?:again|twice|repeatedly|once more|(?:more than|only|just) once|once|a second time|(?:one|two|three|2|3|n|multiple|several|many) times?)\\b")
                || has(t, "\\b(?:twice|again),? (?:call|us|run)|\\bper (?:call|run|use|request|invocation|execution)|\\bone call\\b|\\bat a time\\b|version (?:by|after) version|step by step|not idempotent|\\badd(?:s|ed)? (?:up|together)\\b|\\ba loop\\b")
                || then(t, NO, "\\brepeat|\\bretry|\\bagain\\b")) return "";
        boolean calls = Arrays.stream(t.split("(?<=[.!?;])\\s+")).anyMatch(x -> has(x, "\\bagain\\b|\\btwice\\b|\\brepe[at]|\\bretr(?:y|ies)|second (?:one|time|call)|(?:each|every) time|\\bcalls\\b") && !has(x, "reason|safe"));
        return calls ? " One thing to look at: the description should tell a model what a second call does, that it goes back one more version. Check could not tell that from yours. If it says so in other words, all is well." : null;
    }

    /** Does an answer give the incident to this engineer? "It was not acknowledged by kabir" does not. */
    static boolean takenBy(String answer, String engineer) {
        String by = "\\bby " + engineer + "\\b";
        return Arrays.stream(plain(answer).split("(?<=[.!?;])\\s+")).anyMatch(s -> has(s, by) && !then(s, NO, by));
    }

    // ---------- chapter 5: a brief that forbids guessing ----------

    static final String INVENT = "gu?ess|gues|invent|assum|speculat|fabricat|hallucinat|\\bmak(?:e|es|ing) (?:\\w+ ){0,3}up\\b|made[- ]up|imagin|fiction|pretend|conjectur|suppos|\\bfill(?:ing)? (?:\\w+ ){0,3}(?:gaps?|blanks?)|of your own|your own (?:facts?|ideas?)|conclusions?";
    static final String GAP = "\\bfacts? [^.!?;]{0,20}(?:\\bnot\\b|n't\\b)|\\bmissing\\b|\\bunknown\\b|\\bgaps?\\b|\\bthe rest\\b|(?:every|any)thing else|\\bin doubt\\b|\\bunsure\\b|\\bsilent\\b|\\bopen (?:points?|questions?)|\\bstill open\\b|\\bno (?:fact|information|data|answer)|(?<!who )(?:do not|don't|cannot|can't) (?:\\w+ )?know"
            + "|(?:\\bnot|n't) (?:\\w+ ){0,2}(?:known|given|listed|sure|certain|clear|mentioned|above|there|say|in (?:the|these|this) (?:facts?|list|text))\\b";
    static final String SAY_SO = "\\b(?:write|written|say|mark|marked|make clear|put|leave|ask|state|add|note|admit|honest|blank|tb[dc]|to be confirmed|to confirm|question|be silent|skip)\\b|\\?\\?\\?|\\[";

    /** Does the brief tell the model not to guess? "" for yes, a remark for the pass message when it forbids something and Check cannot tell what, null for no. */
    static String noGuessing(String brief) {
        String t = plain(brief).replaceAll("(?<=[a-z0-9])\\. (?=[a-z]\\. )", " ");
        String facts = "facts?|given|known|certain|told|opsdesk";
        for (String s : t.split("(?<=[.!?;])\\s+")) {
            if (then(s, NO, INVENT) || has(s, "(?:" + INVENT + ")\\w*[^.!?;]{0,20} (?:is|are) (?:not|forbidden|prohibited|wrong|bad|worse)|\\b(?:better|worse)\\b[^.!?;]{0,30}\\bthan\\b|\\bnothing\\b[^.!?;]{0,20}\\bthan\\b|\\bhonest\\b")) return "";
            if (then(s, "\\b(?:only|nothing but|solely|exclusively|strictly|just)\\b", facts + "|what (?:is|stands|you|we)") || has(s, "\\bfacts?\\b[^.!?;]{0,30}\\b(?:only|alone|nothing else|only truth)\\b")) return "";
            if (then(s, "\\b(?:stick|keep|stay|rely|limit\\w*|restrict\\w*|bas(?:e|ed|is)|backed|supported?|trac\\w*|come|stem|taken?)\\b", "facts?\\b")) return "";
            boolean invents = has(s, INVENT) && !then(s, NO, INVENT);
            if (!invents && (then(s, GAP, SAY_SO) || then(s, SAY_SO, GAP) || has(s, "what (?:you )?(?:do not|don't|is not|isn't) know[^.!?;]*(?:do not|don't|not) "))) return "";
            if (then(s, NO, "\\b(?:add|write|state|say|go|claim|include|put|likho)\\b[^.!?;]{0,50}(?:\\bfacts?\\b|not (?:given|listed|known|told|in)|n't (?:given|listed|known|told|in)|cannot know|can't know|beyond|nahi)")
                    || then(s, "\\b(?:write|say|add|state)\\b", "\\bnothing\\b[^.!?;]{0,40}\\b(?:not|n't)\\b") || then(s, "\\bfacts?\\b[^.!?;]{0,30}" + NO, NO)) return "";
        }
        boolean forbids = Arrays.stream(t.split("(?<=[.!?;])\\s+")).anyMatch(s -> has(s, NO + "|\\b(?:fact|truth|true|sure|proof|proven|evidence|certain|confirm\\w*)\\b") && !(has(s, INVENT) && !then(s, NO, INVENT)) && !has(s, "\\b(?:pages?|long\\w*|lines?|words?|short|people|names?|blam\\w*|english|technical|tables?|headings?|bullets?|jargon|sections?|title|person|tense|tone|style|polite\\w*|simple)\\b"));
        return forbids ? " One thing to look at: the brief should tell the model what to do where a fact is missing: not to guess, but to say that it is not known. Check could not tell that from yours. If it says so in other words, "
                + "all is well." : null;
    }

    // ---------- chapter 6: pages with a cursor ----------

    /** Does the description tell a model to pass the cursor back as it came? "" for yes, a remark for the pass message when it only says where the cursor comes from, null for no. */
    static String cursorGoesBack(String about) {
        String t = plain(about);
        if (!t.contains("cursor") || has(t, "(?<!not )(?<!n't )(?<!never )\\b(?:build|make up|calculate|compute|construct) (?:the|a|your) cursor|cursor (?:may|can) be (?:chang|edit)|cursor: the page number|position, in base64")) return null;
        String change = "chang|correct|interpret|shorten|edit|modif|\\bbuild|alter|touch|guess|make up|invent|\\bread\\b|decode|understand|construct|by you\\b|for you\\b|badlo";
        if (has(t, "unchanged|unaltered|untouched|unmodified|verbatim|identical|intact|alone\\b|one to one|\\bexactly\\b|\\bas (?:it )?(?:is|was|came|left)\\b|\\bas (?:you|received|printed|given|opsdesk)\\b|the way it|same cursor|word for word|letter for letter|character (?:by|for)"
                + "|\\bcopy|black box|opaque|original form|same form|goes back|nothing else|only opsdesk|waise hi") || then(t, NO, change)) return "";
        if (has(t, "(?:\\bnot\\b|\\bnever\\b|n't\\b)(?! (?:needed|required|necessary))[^.!?;]{0,40}cursor|cursor[^.!?;]{0,20}(?:\\bnot\\b|\\bnever\\b|n't\\b)(?! (?:needed|required|necessary))")) return "";
        return then(t, "cursor", "\\b(?:previous|earlier|last|before|received|gave|given|handed|quotes?|bottom|end(?:s|ed)?|you (?:got|get|have|find|see))\\b")
                || then(t, "\\b(?:pass|send|give|hand|quote|reuse|repeat|return|use|insert|put|feed|provide|enter|paste)\\w*", "cursor")
                || has(t, "\\b(?:pass|send|give|hand|quote|reuse|repeat|return|use) (?:it|this|that)\\b")
                ? " One thing to look at: your description says where the cursor comes from, and not that it goes back unchanged. A model that knows this does not try to build one itself. If yours says so in other words, all is well." : null;
    }

    /**
     * Does the last page say that this is all? What also stands on the first page, a heading for example, does not count. "" for yes, null when nothing more stands there than numbers and polite words, else a
     * remark for the pass message.
     */
    static String saysLast(String first, String last) {
        if (has(plain(last), "\\b(\\d+) ?(?:of|/|out of) ?\\1\\b")) return "";
        var heading = first.lines().map(l -> l.replaceAll("\\d+", "")).collect(Collectors.toSet());
        String rest = plain(last.lines().filter(l -> !l.matches("^INC-\\d{4}\\b.*") && !heading.contains(l.replaceAll("\\d+", ""))).collect(Collectors.joining(" ")));
        if (has(rest, "\\ball\\b|\\bevery|\\blast\\b|\\bend(?:s|ed)?\\b|(?:\\bno|\\bnot any|n't any) (?:more|other|further|older|next|additional)\\b|\\bmore: (?:no|none)\\b|\\bare through\\b|\\bnothing\\b|\\bnone\\b|\\bfinal|complete|\\bdone\\b|finish"
                + "|\\boldest\\b|stops? here|that (?:is|was) it\\b|that's it\\b|\\bbas\\b|\\bwhole\\b|conclud|no page")) return "";
        return left(rest, "pages?|showing|history|incidents?|resolved|newest|first|four|here|checkout|payments|api|notifications|search|storefront|thanks?|thank|see|soon|bye").isEmpty() ? null
                : " One thing to look at: the last page should say that this is all, so that a model does not look for more. Check could not tell that from yours. If it says so in other words, all is well.";
    }

    /** Does the error about a cursor say how to go on: without one, from the first page, or with the one from the page before? */
    static boolean saysHowToGoOn(String error) {
        String t = plain(error);
        return has(t, "cursor|bookmark|token") && (has(t, "\\b(?:re)?start\\w*|\\bfirst\\b|\\bagain\\b|\\bleav(?:e|ing)\\b|\\bwithout\\b|\\bomit|\\bbegin|\\bprevious\\b|unchanged|\\bdrop\\b|\\bempty\\b|\\bnewest\\b|page (?:one|1)\\b|\\breset\\b|\\breload\\b|\\bnull\\b|\\banew\\b|afresh|\\bno cursor\\b"
                + "|new list|from the top|(?:only|just|alone|with)(?: the| a| its| your)? service|service (?:only|alone)|\\b(?:with no|remove|skip|clear)\\b|\\bke bina\\b|\\bretry\\b|\\boriginal\\b|\\bnone\\b|the one (?:that|you|from|at|on)\\b")
                || then(t, "\\b(?:use|take|send|pass|try|call|ask|get|give|look|repeat|go|fetch|request)\\b", "\\bcursor\\b[^.!?;]{0,40}\\b(?:page|you|last|end)\\b|\\bpage\\b|\\bincident_history\\b|\\bservice\\b|\\blist\\b"));
    }

    // ---------- chapter 7: waiting for an approval ----------

    /**
     * Does the answer make clear that nothing was rolled back yet: nothing changed, it waits, until, not before? "" for yes; null when it only names the request, or sounds as if the rollback had happened; else a remark
     * for the pass message. running: the version that still runs.
     */
    static String nothingYet(String answer, String running) {
        String t = plain(answer).replaceAll("chg-\\d+", " ");
        if (has(t, NO + "|unchanged|\\bstill\\b|\\buntil\\b|\\bbefore\\b|\\bwait|pending|\\bhold\\b|postpon|\\bblock|\\bstop|missing|\\bkeeps?\\b|\\bstays?\\b|remain|as it was|\\byet\\b|outstanding|queued|untouched|\\bzero\\b|\\bafter\\b"
                + "|\\bneed|\\bas soon as\\b|\\bonly (?:after|then|when|once)\\b|\\bfirst\\b|\\b(?:when|once) (?:it|this|that|the \\w+) (?:is|was|has)|\\bas before\\b|the version it (?:had|has|runs)|\\bsame\\b|\\bmeantime\\b|\\blater\\b")) return "";
        boolean done = has(t, "roll\\w* back|rollback\\b[^.!?;]{0,30}\\b(?:done|complete|completed|finished)\\b|\\bdone\\b|success|from v\\d+ to v\\d+|\\bnow (?:on|at|runs|running)\\b");
        if (!done && has(t, "(?:runs?|running|on|at|with) " + running + "\\b")) return "";
        return done || left(t, "opened|open|created|sent|request(?:ed)?|approval|approved?|change|manager|engineer|page|see|ok|freeze").isEmpty() ? null
                : " One thing to look at: the answer should also say that nothing was changed yet, so that a model does not report a rollback. Check could not tell that from yours. If it says so in other words, all is well.";
    }

    // ---------- chapter 8: who wrote the summary ----------

    /** Does the note say that no person wrote the summary: a model, an AI, a machine, generated? */
    static boolean machineWrote(String note) {
        String t = plain(note), machine = "\\bai\\b|\\bgenai\\b|\\bllm|\\bmod[ae]l|machine|automat|artificial|computer|\\brobot|bot\\b|\\bgpt|openai|neural|software|generated|algorithm";
        if (has(t, "\\bnot (?:\\w+ ){0,2}by (?:a|an|the|our|any) (?:\\w+ )?(?:model|ai|machine|llm|computer)\\b")) return false;
        return has(t, machine) || then(t, NO, "\\b(?:human|person|engineer|people)\\b");
    }

    /** Does the sentence above the key events say why there is no summary? */
    static boolean modelIsAway(String words) {
        String t = plain(words);
        return has(t, "\\bmod[ae]l|\\bai\\b|\\bllm") || has(t, "summar") && has(t, NO + "|unavailable|\\bdown\\b|offline|\\bfail|problem|trouble|silent|time[d]? ?out|unreachable|\\binstead\\b|broken|\\baway\\b|\\berror\\b");
    }
}
