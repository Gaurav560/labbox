package com.atlas.check;

import java.lang.reflect.Constructor;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import com.atlas.EvalController;
import com.atlas.Golden;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

/** Chapter 16: measuring retrieval on golden questions, and a judge model for answers. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch16Check {
    static final FakeOpenAi AI = new FakeOpenAi();
    static final JsonMapper JSON = JsonMapper.builder().build();

    @DynamicPropertySource
    static void ai(DynamicPropertyRegistry r) {
        r.add("spring.ai.openai.base-url", AI::baseUrl);
        r.add("spring.ai.openai.api-key", () -> "check-key");
    }

    @AfterAll
    static void stop() {
        AI.stop();
    }

    @Autowired
    MockMvc mvc;

    String call(String path, String... params) throws Exception {
        var req = get(path);
        for (int i = 0; i + 1 < params.length; i += 2) req = req.param(params[i], params[i + 1]);
        return mvc.perform(req).andReturn().getResponse().getContentAsString();
    }

    /** All the text of the messages with this role in a request, whether plain or in parts. */
    static String text(JsonNode request, String role) {
        StringBuilder b = new StringBuilder();
        for (JsonNode m : request.path("messages")) {
            if (!role.equals(m.path("role").asString())) continue;
            JsonNode c = m.path("content");
            if (c.isArray()) {
                for (JsonNode p : c) b.append(p.path("text").asString("")).append(" ");
            } else {
                b.append(c.asString("")).append(" ");
            }
        }
        return b.toString();
    }

    static String cut(String s) {
        return s.length() > 160 ? s.substring(0, 160) + "..." : s;
    }

    @Autowired
    ApplicationContext context;

    /**
     * A store whose answers we know. It obeys topK and similarityThreshold, as every store does. For the golden questions:
     * the 1st finds its card in first place, the 2nd in third place, the 3rd only in fourth place, the 4th in first place
     * but with a similarity of 0.30, and the 5th finds nothing. All later questions find their card, each with two of its chunks,
     * but for one: see outOfOrder().
     */
    static VectorStore knownStore() {
        return (VectorStore) Proxy.newProxyInstance(Ch16Check.class.getClassLoader(), new Class<?>[] {VectorStore.class}, (proxy, method, args) -> {
            if (method.getName().equals("similaritySearch") && args != null && args.length == 1 && args[0] instanceof SearchRequest request) return known(request);
            if (method.isDefault()) return InvocationHandler.invokeDefault(proxy, method, args);
            if (method.getName().equals("toString")) return "the store of the check";
            if (method.getName().equals("hashCode")) return 1;
            if (method.getName().equals("equals")) return proxy == args[0];
            throw new UnsupportedOperationException(method.getName());
        });
    }

    /** A later question that comes before the other misses in the alphabet. It finds nothing, too: so a sorted list of misses does not look like the order of the golden set. */
    static int outOfOrder() {
        for (int n = 5; n < Golden.QUESTIONS.size(); n++) if (Golden.QUESTIONS.get(n).question().compareTo(Golden.QUESTIONS.get(2).question()) < 0) return n;
        return -1;
    }

    /** A search text that is no golden question, if there was one. */
    static volatile String oddQuery;

    /** Did a search name the card that it wants to find? */
    static volatile boolean filtered;

    static List<Document> known(SearchRequest request) {
        if (request.hasFilterExpression()) filtered = true;
        int n = 0;
        while (n < Golden.QUESTIONS.size() && !Golden.QUESTIONS.get(n).question().equals(request.getQuery())) n++;
        if (n == Golden.QUESTIONS.size()) {
            oddQuery = String.valueOf(request.getQuery());
            return List.of();
        }
        String card = Golden.QUESTIONS.get(n).file();
        if (n == outOfOrder()) return List.of();
        List<Document> ranked = switch (n) {
            case 1 -> List.of(doc("other-1.md", 0.60), doc("other-2.md", 0.50), doc(card, 0.40), doc("other-3.md", 0.36));
            case 2 -> List.of(doc("other-1.md", 0.60), doc("other-2.md", 0.50), doc("other-3.md", 0.45), doc(card, 0.40));
            case 3 -> List.of(doc(card, 0.30), doc("other-1.md", 0.20));
            case 4 -> List.of(doc("other-1.md", 0.40), doc("other-2.md", 0.38));
            default -> List.of(doc(card, 0.60), doc(card, 0.50), doc("other-1.md", 0.40));
        };
        return ranked.stream().filter(d -> d.getScore() >= request.getSimilarityThreshold()).limit(request.getTopK()).toList();
    }

    static Document doc(String file, double score) {
        return Document.builder().text("a card").metadata("file", file).score(score).build();
    }

    /** GET /eval/retrieval of the learner's controller, with the store of the check in place of the real one. */
    JsonNode measuredWithKnownStore() throws Exception {
        Constructor<?> c = EvalController.class.getDeclaredConstructors()[0];
        c.setAccessible(true);
        VectorStore known = knownStore();
        Object[] args = Arrays.stream(c.getParameterTypes()).map(t -> t.isInstance(known) ? known : context.getBean(t)).toArray();
        MockMvc alone = MockMvcBuilders.standaloneSetup(c.newInstance(args)).build();
        return JSON.readTree(alone.perform(get("/eval/retrieval")).andReturn().getResponse().getContentAsString());
    }

    @Test
    void retrievalEval() {
        R.task("retrieval_eval", () -> {
            AI.reset();
            JsonNode live = JSON.readTree(call("/eval/retrieval"));
            int all = Golden.QUESTIONS.size();
            if (live.path("total").asInt(-1) != all) {
                R.fail("retrieval_eval", "total should count every golden question.", String.valueOf(all), live.path("total").toString());
                return;
            }
            if (live.path("hits").asInt(-1) + live.path("misses").size() != all) {
                R.fail("retrieval_eval", "hits and misses together should be all golden questions, each of them counted once (also when two chunks of its card were found). We counted " + live.path("hits") + " hits and " + live.path("misses").size() + " misses.");
                return;
            }
            oddQuery = null;
            filtered = false;
            JsonNode r = measuredWithKnownStore();
            List<String> misses = new ArrayList<>();
            for (JsonNode m : r.path("misses")) misses.add(m.asString());
            String first = Golden.QUESTIONS.get(0).question(), third = Golden.QUESTIONS.get(1).question(), fourth = Golden.QUESTIONS.get(2).question();
            String weak = Golden.QUESTIONS.get(3).question(), nothing = Golden.QUESTIONS.get(4).question();
            List<String> expected = new ArrayList<>(List.of(fourth, weak, nothing));
            if (outOfOrder() > 0) expected.add(Golden.QUESTIONS.get(outOfOrder()).question());
            if (oddQuery != null) {
                R.fail("retrieval_eval", "the store was asked for \"" + cut(oddQuery) + "\". Search for the golden question itself, word for word.");
            } else if (filtered) {
                R.fail("retrieval_eval", "your search has a filter that already names the card. Atlas does not know beforehand which card holds the answer, so such a measurement always looks good. Search all chunks, and compare the files afterwards.");
            } else if (misses.stream().anyMatch(m -> Golden.QUESTIONS.stream().noneMatch(g -> g.question().equals(m)))) {
                R.fail("retrieval_eval", "misses should list the golden questions themselves, so that you can read what went wrong.", expected.toString(), cut(misses.toString()));
            } else if (misses.contains(first) && !misses.contains(nothing)) {
                R.fail("retrieval_eval", "hits and misses look swapped: a question whose card was found is a hit.");
            } else if (misses.contains(first)) {
                R.fail("retrieval_eval", "every question was counted as a miss, also one whose card came first. One fitting chunk makes a hit: compare the golden file with the metadata file of each chunk.", expected.toString(), cut(misses.toString()));
            } else if (misses.contains(third)) {
                R.fail("retrieval_eval", "a card in third place, with a similarity of 0.40, was counted as a miss. A question is a hit when its card is anywhere among the 3 closest chunks of 0.35 or more.");
            } else if (!misses.isEmpty() && !misses.contains(nothing)) {
                R.fail("retrieval_eval", "for one question the search found only chunks of other cards, and it was counted as a hit. Finding something is not enough: compare the file of each chunk with the golden file.");
            } else if (!misses.isEmpty() && !misses.contains(fourth)) {
                R.fail("retrieval_eval", "a card in fourth place was counted as a hit. Look only at the 3 closest chunks.");
            } else if (!misses.isEmpty() && !misses.contains(weak)) {
                R.fail("retrieval_eval", "a card with a similarity of 0.30 was counted as a hit. Search as Atlas does, with a similarity of at least 0.35.");
            } else if (!misses.equals(expected)) {
                R.fail("retrieval_eval", "misses should list the questions whose card was not found, in the order of the golden set.", expected.toString(), cut(misses.toString()));
            } else if (r.path("hits").asInt(-1) != all - expected.size()) {
                R.fail("retrieval_eval", r.path("hits").asInt(-1) > all ? "hits is higher than the number of questions. Two chunks of the same card can be found for one question: count the question, not its chunks." : "hits should count the questions whose card was found.", String.valueOf(all - expected.size()), r.path("hits").toString());
            } else {
                R.pass("retrieval_eval", "All " + all + " golden questions are searched and counted, and the misses are listed. Now every change can be compared with a number.");
            }
        });
    }

    /** Is this the judge's request? It has the evaluator's own words, or, with a prompt of the learner's own, at least Atlas's answer in it. */
    static boolean judges(String request) {
        return request.contains("Your task is to evaluate") || request.contains("The wire is 15 metres long.");
    }

    @Test
    void judgeAnswer() {
        R.task("judge_answer", () -> {
            for (String verdict : List.of("YES", "NO")) {
                AI.reset();
                AI.script = b -> judges(b) ? FakeOpenAi.Reply.text(verdict) : FakeOpenAi.Reply.text("The wire is 15 metres long.");
                JsonNode r = JSON.readTree(call("/ask/judged", "q", "How long is the wire of the Foucault pendulum?"));
                String judgeRequest = AI.chatRequests.stream().filter(Ch16Check::judges).findFirst().orElse("");
                if (judgeRequest.isEmpty()) {
                    R.fail("judge_answer", "no judge was asked. Evaluate the answer with a RelevancyEvaluator built on its own ChatClient.");
                    return;
                }
                if (!judgeRequest.contains("The wire is 15 metres long.") || !judgeRequest.contains("15 metre steel wire")) {
                    R.fail("judge_answer", "the judge should read three things: the question, the documents that were found, and Atlas's answer.");
                    return;
                }
                if (judgeRequest.contains("Your task is to evaluate") && judgeRequest.indexOf("How long is the wire of the Foucault pendulum?") > judgeRequest.indexOf("The wire is 15 metres long.")) {
                    R.fail("judge_answer", "the question and the answer are exchanged, so the judge grades the question. Both are Strings, and Java cannot warn you. An EvaluationRequest wants the question first and the answer last.", "question, documents, answer", "answer, documents, question");
                    return;
                }
                if (judgeRequest.contains("Context information is below") || judgeRequest.contains("You are Atlas")) {
                    R.fail("judge_answer", "the judge's ChatClient carries Atlas's " + (judgeRequest.contains("You are Atlas") ? "system prompt, so the judge thinks that it is Atlas." : "search.") + " Give the judge a new client of its own, made from the model.");
                    return;
                }
                if (AI.chatRequests.size() > 2) {
                    R.fail("judge_answer", "one question called the model " + AI.chatRequests.size() + " times. Two calls are enough: one for the answer, and one for the verdict.", "2 calls", AI.chatRequests.size() + " calls");
                    return;
                }
                if (!"The wire is 15 metres long.".equals(r.path("answer").asString(""))) {
                    R.fail("judge_answer", "the visitor should still get Atlas's answer in the field answer, unchanged.", "The wire is 15 metres long.", r.path("answer").asString(""));
                    return;
                }
                boolean expected = verdict.equals("YES");
                if (r.path("relevant").asBoolean(!expected) != expected) {
                    R.fail("judge_answer", "relevant should be the judge's verdict, evaluate(...).isPass().", "relevant " + expected + " when the judge says " + verdict, cut(r.toString()));
                    return;
                }
            }
            R.pass("judge_answer", "A second model now grades every answer against the question and the cards: YES passes, NO is flagged.");
        });
    }
}
