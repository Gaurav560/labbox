package com.atlas.check;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import java.awt.image.BufferedImage;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.util.Base64;

import javax.imageio.ImageIO;

import org.springframework.mock.web.MockMultipartFile;

/** Chapter 15: a picture and a question in one message, and an exhibit recognised from a photo. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch15Check {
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

    /** A tiny, valid PNG picture (one pixel). */
    static final byte[] PNG = Base64.getDecoder().decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==");

    /** A photo of 1600 by 1200 pixels, as a JPEG. */
    static byte[] bigPhoto() throws Exception {
        var out = new ByteArrayOutputStream();
        ImageIO.write(new BufferedImage(1600, 1200, BufferedImage.TYPE_INT_RGB), "jpg", out);
        return out.toByteArray();
    }

    /** The picture that travelled in a request: its type as the request names it, the words in the same message, and its longer side in pixels. */
    record Sent(String type, String words, int side) {}

    /** The first picture in a user message of this request, or null. */
    static Sent picture(JsonNode request) throws Exception {
        for (JsonNode m : request.path("messages")) {
            if (!"user".equals(m.path("role").asString())) continue;
            StringBuilder words = new StringBuilder();
            String url = null;
            for (JsonNode p : m.path("content")) {
                words.append(p.path("text").asString("")).append(" ");
                String u = p.path("image_url").path("url").asString("");
                if (url == null && u.startsWith("data:image/")) url = u;
            }
            if (url == null) continue;
            BufferedImage image = ImageIO.read(new ByteArrayInputStream(Base64.getDecoder().decode(url.substring(url.indexOf(',') + 1))));
            return new Sent(url.substring(5, url.indexOf(';')), words.toString(), image == null ? 0 : Math.max(image.getWidth(), image.getHeight()));
        }
        return null;
    }

    /** What both tasks need: one request with the picture, as a JPEG, and the big photo of a phone made small. Says what is wrong, or returns the picture. */
    static Sent sent(String task, boolean big) throws Exception {
        JsonNode request = AI.chat(-1);
        Sent picture = picture(request);
        String words = text(request, "user").strip();
        if (picture == null && words.isEmpty()) {
            R.fail(task, "neither a question nor a picture reached the model: the request has no user message. A user message needs a text, also when it carries a picture.");
            return null;
        }
        if (picture == null) {
            R.fail(task, "the question reached the model without the picture. Put both into one user message: the user spec takes a text and media.", "a text and a picture", "only a text: " + cut(words));
            return null;
        }
        if (!picture.type().equals("image/jpeg")) {
            R.fail(task, "the picture travelled under the wrong type. Photos.shrink makes a JPEG, and its type stands ready in the variable type.", "image/jpeg", picture.type());
            return null;
        }
        if (AI.chatRequests.size() > 1) {
            R.fail(task, "the model was asked " + AI.chatRequests.size() + " times for one photo, and every call costs money. One request carries the question and the picture.", "1 request", AI.chatRequests.size() + " requests");
            return null;
        }
        if (big && picture.side() > 1024) {
            R.fail(task, "the visitor's original photo went to the model. Send picture, the small copy: it costs far fewer tokens.", "at most 1024 pixels wide", picture.side() + " pixels wide");
            return null;
        }
        if (big && picture.side() < 768) {
            R.fail(task, "the photo was made too small. In the lesson's table the model recognised the pendulum with 768 pixels, and no longer with 640. Keep the 1024 of the variable picture.", "1024 pixels wide", picture.side() + " pixels wide");
            return null;
        }
        return picture;
    }

    String send(String path, String... params) throws Exception {
        return send(PNG, path, params);
    }

    String send(byte[] photo, String path, String... params) throws Exception {
        var req = multipart(path).file(new MockMultipartFile("image", "photo", "application/octet-stream", photo));
        for (int i = 0; i + 1 < params.length; i += 2) req.param(params[i], params[i + 1]);
        return mvc.perform(req).andReturn().getResponse().getContentAsString();
    }

    @Test
    void imageQuestion() {
        R.task("image_question", () -> {
            for (boolean big : new boolean[]{false, true}) {
                String question = big ? "Why does the ball never stop?" : "Who built this one?", says = big ? "A motor under the floor helps it a little." : "The museum's own workshop did.";
                AI.reset();
                AI.script = b -> FakeOpenAi.Reply.text(says);
                String answer = send(big ? bigPhoto() : PNG, "/look", "q", question);
                if (AI.chatRequests.isEmpty()) {
                    R.fail("image_question", "POST /look never asked the model.", says, cut(answer));
                    return;
                }
                Sent picture = sent("image_question", big);
                if (picture == null) return;
                if (!picture.words().contains(question)) {
                    if (text(AI.chat(-1), "user").contains(question)) R.fail("image_question", "the question and the picture went out in two messages. They belong together in one user message: the user spec takes a text and media.", "one user message", "two user messages");
                    else R.fail("image_question", "the picture arrived, but the visitor's question did not. It is in the parameter q.", question, cut(picture.words()));
                    return;
                }
                if (!answer.contains(says)) {
                    R.fail("image_question", "the model answered, but /look gave back something else. Return the text of its answer.", says, cut(answer));
                    return;
                }
            }
            R.pass("image_question", "The question and the picture travelled together in one message, as a data URL: Atlas can see.");
        });
    }

    static final java.util.List<String> EXHIBITS = java.util.List.of("Foucault pendulum", "Planetarium dome", "Mangalyaan model", "Vikram lander model", "Rajasaurus skull",
            "DNA double helix", "Camera obscura", "Prism room", "Whispering dishes", "Bicycle generator", "Solar tree");

    @Test
    void exhibitFromPhoto() {
        R.task("exhibit_from_photo", () -> {
            for (boolean big : new boolean[]{false, true}) {
                String says = big ? "{\"exhibit\":\"none\",\"clue\":\"A steam engine outdoors.\"}" : "{\"exhibit\":\"Prism room\",\"clue\":\"A rainbow spreads across the floor from a glass prism.\"}";
                AI.reset();
                AI.script = b -> FakeOpenAi.Reply.text(says);
                String body = send(big ? bigPhoto() : PNG, "/identify");
                if (AI.chatRequests.isEmpty()) {
                    R.fail("exhibit_from_photo", "the model was never asked. Send the picture with a question that lists the exhibits.");
                    return;
                }
                Sent picture = sent("exhibit_from_photo", big);
                if (picture == null) return;
                String asked = picture.words().split("Your response should be in JSON", 2)[0].strip();  // the learner's own words, without what Spring AI adds
                var hole = java.util.regex.Pattern.compile("\\{([A-Za-z_]\\w*)}").matcher(asked);
                if (hole.find()) {
                    R.fail("exhibit_from_photo", "nobody filled the placeholder {" + hole.group(1) + "}, so the model read it as it stands. Give the template its value with .param(name, value), as in chapter 2.", "the names of the exhibits", cut(asked));
                    return;
                }
                var missing = EXHIBITS.stream().filter(n -> !asked.contains(n)).toList();
                if (!missing.isEmpty()) {
                    R.fail("exhibit_from_photo", "the question should offer every name in EXHIBITS, so that the model picks one of the museum's own exhibits.", "all " + EXHIBITS.size() + " names", missing.size() + " missing, for example " + missing.get(0) + ", in: " + cut(asked));
                    return;
                }
                if (EXHIBITS.stream().anyMatch(n -> java.util.regex.Pattern.compile(n + "\\p{L}|\\p{L}" + n).matcher(asked).find())) {
                    R.fail("exhibit_from_photo", "the names run into each other, and the model cannot see where one ends. String.join(\", \", list) puts a comma between them.", "Foucault pendulum, Planetarium dome, ...", cut(asked.substring(Math.max(0, asked.indexOf(EXHIBITS.get(0))))));
                    return;
                }
                String[] halves = picture.words().split("Your response should be in JSON", 2);
                boolean inTheField = ((halves.length > 1 ? halves[1] : "") + AI.chat(-1).path("response_format")).toLowerCase().contains("none");  // the word may also stand in the description of the record's field: Spring AI sends it along
                if (!inTheField && !asked.toLowerCase().contains("none")) {
                    R.fail("exhibit_from_photo", "the question does not say what to answer for a photo of something else. Ask for the word none in that case, so that the website can rely on it.", "a question that offers the answer none", cut(asked));
                    return;
                }
                if (!inTheField && !asked.toLowerCase().replaceAll("none\\s+(of|fits?|match(es|ing)?|appl(y|ies)|(is|are|was) (right|correct|shown|there|in|on|visible|similar|known))\\b"
                        + "|\\b(if|when) (you|there|it|the (photo|picture|image))( \\w+)? (find|see|is|are|shows?|contains?|recogni[sz]e) none\\b", "").contains("none")) {
                    R.fail("exhibit_from_photo", "the word none stands in your question, but not as the answer. Tell the model to answer with exactly this word when the photo shows something else.", "for example: ... answer none.", asked.length() > 160 ? "..." + asked.substring(asked.length() - 160) : asked);
                    return;
                }
                if (!(picture.words() + AI.chat(-1).path("response_format")).contains("\"clue\"")) {
                    R.fail("exhibit_from_photo", "the model was not told the shape to answer in. End the chain with entity(...) and the record Sighting: Spring AI then adds the record's JSON schema to the request, and reads the answer into it.");
                    return;
                }
                if (!JSON.readTree(says).equals(JSON.readTree(body))) {
                    R.fail("exhibit_from_photo", "the model gave a Sighting, but /identify gave back something else.", says, cut(body));
                    return;
                }
            }
            R.pass("exhibit_from_photo", "A photo in, a Sighting out: the exhibit's name, from the museum's own list, and the clue that gave it away.");
        });
    }
}
