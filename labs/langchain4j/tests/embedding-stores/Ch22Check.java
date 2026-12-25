package com.setu.check;

import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Cards;
import com.setu.Store;

import dev.langchain4j.data.segment.TextSegment;
import dev.langchain4j.model.embedding.EmbeddingModel;
import dev.langchain4j.model.openai.OpenAiEmbeddingModel;
import dev.langchain4j.store.embedding.EmbeddingSearchRequest;
import dev.langchain4j.store.embedding.EmbeddingStore;

class Ch22Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    static EmbeddingModel model() {
        return OpenAiEmbeddingModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("ai-embed").build();
    }

    @Test
    void storeCards() {
        R.task("store_cards", () -> {
            EmbeddingModel model = model();
            EmbeddingStore<TextSegment> store = Store.load(model, Cards.ALL);
            var all = store.search(EmbeddingSearchRequest.builder().queryEmbedding(model.embed("refund").content()).maxResults(20).minScore(0.0).build()).matches();
            if (all.size() != Cards.ALL.size()) {
                R.fail("store_cards", "The store holds " + all.size() + " entries; it should hold one per card. Go through the cards; for each one, embed its segment and add the embedding and the segment to the store.",
                        String.valueOf(Cards.ALL.size()), String.valueOf(all.size()));
                return;
            }
            TextSegment top = all.get(0).embedded();
            if (top == null || !"Refunds".equals(top.metadata().getString("title")) || !"rule".equals(top.metadata().getString("type"))) {
                R.fail("store_cards", top == null ? "The store has the embeddings, but not the cards behind them. Add each embedding together with its segment."
                        : "The segment must also carry the card's title and type, as metadata with the keys \"title\" and \"type\".",
                        "metadata title=Refunds, type=rule", top == null ? "no segment stored" : top.metadata().toMap().toString());
                return;
            }
            for (var match : all) {
                TextSegment stored = match.embedded();
                String title = stored.metadata().getString("title");
                Cards.Card card = Cards.ALL.stream().filter(c -> c.title().equals(title)).findFirst().orElse(null);
                if (card == null || !card.text().equals(stored.text())) {
                    R.fail("store_cards", "Each segment must hold the whole text of its card, because that is what will be read later. Make the segment from card.text().",
                            card == null ? "one entry for each card, with its own title" : card.text(), title + ": " + stored.text());
                    return;
                }
                if (!card.type().equals(stored.metadata().getString("type"))) {
                    R.fail("store_cards", "The entry \"" + title + "\" carries the type of another card. Put each card's own type into its metadata: card.type().", "type=" + card.type(), "type=" + stored.metadata().getString("type"));
                    return;
                }
                if (dev.langchain4j.store.embedding.CosineSimilarity.between(match.embedding(), model.embed(card.text()).content()) < 0.999) {
                    R.fail("store_cards", "The entry \"" + title + "\" has the embedding of another text. Embed the card's text: the search compares questions with what the card says.",
                            "the embedding of the card's text", "the embedding of something else, perhaps the title");
                    return;
                }
            }
            // Two other cards: the store must hold what the method was given, not always the six of the railway.
            var two = List.of(new Cards.Card("Cloakroom", "rule", "The cloakroom at Pune station is open from 6 to 22."), new Cards.Card("Porters", "rule", "Porters wear a blue shirt."));
            var titles = Store.load(model, two).search(EmbeddingSearchRequest.builder().queryEmbedding(model.embed("refund").content()).maxResults(20).minScore(0.0).build()).matches()
                    .stream().map(m -> m.embedded().metadata().getString("title")).sorted().toList();
            if (!List.of("Cloakroom", "Porters").equals(titles)) {
                R.fail("store_cards", "The railway's six cards are stored well. But for a list of two other cards the store holds something else. Go through the parameter cards, not through Cards.ALL.", "[Cloakroom, Porters]", titles.toString());
                return;
            }
            R.pass("store_cards", "Six cards, each stored as a vector with its text and metadata: an embedding store, in memory.");
        });
    }

    @Test
    void searchStore() {
        R.task("search_store", () -> {
            EmbeddingModel model = model();
            EmbeddingStore<TextSegment> store = new dev.langchain4j.store.embedding.inmemory.InMemoryEmbeddingStore<>();
            for (Cards.Card c : Cards.ALL) {
                TextSegment s = TextSegment.from(c.text(), dev.langchain4j.data.document.Metadata.from("title", c.title()).put("type", c.type()));
                store.add(model.embed(s).content(), s);
            }
            List<String> got = Store.search(store, model, "Can I take my bicycle?", 3);
            if (!List.of("Luggage").equals(got)) {
                String hint = got != null && got.size() > 1 && got.get(0).equals("Luggage")
                        ? "Luggage is first, but weaker matches came too. The request also needs a minimum score, 0.7."
                        : "Embed the question, ask the store for the closest entries (at most max, scoring at least 0.7), and return each match's title.";
                R.fail("search_store", "search(\"Can I take my bicycle?\") should find only the Luggage card. " + hint, "[Luggage]", String.valueOf(got));
                return;
            }
            if (!List.of("Monsoon").equals(Store.search(store, model, "Heavy rain on the ghat", 1))) {
                R.fail("search_store", "search(\"Heavy rain on the ghat\", 1) should find the Monsoon card.", "[Monsoon]", String.valueOf(Store.search(store, model, "Heavy rain on the ghat", 1)));
                return;
            }
            // No card is near enough: an empty list, not null, not a sentence, and not the least bad card.
            FAKE.unrelated = "capital of france";
            List<String> none = Store.search(store, model, "What is the capital of France?", 2);
            FAKE.unrelated = null;
            if (none == null || !none.isEmpty()) {
                R.fail("search_store", "No card reaches 0.7 for \"What is the capital of France?\", so the list must be empty: " + (none == null ? "an empty list, not null, because the caller goes through it."
                        : Cards.ALL.stream().anyMatch(c -> none.contains(c.title())) ? "a card that scores less does not belong in it." : "it holds only titles of cards, and there is none."), "[]", String.valueOf(none));
                return;
            }
            // Two cards score over 0.7 here, so max decides how many come back.
            List<String> one = Store.search(store, model, "refund for my luggage", 1);
            if (!List.of("Refunds").equals(one)) {
                R.fail("search_store", "Two cards match \"refund for my luggage\", and max is 1, so only the better one should come back. Give max to the search request.", "[Refunds]", String.valueOf(one));
                return;
            }
            // Three cards with known scores for the bicycle question: 1.00, 0.71 and 0.69. The limit is between the last two.
            EmbeddingStore<TextSegment> three = new dev.langchain4j.store.embedding.inmemory.InMemoryEmbeddingStore<>();
            String[][] texts = {{"Bicycles", "A bicycle travels in the guard's van."}, {"Day trips", "refund, luggage, bicycle, pet, wheelchair, instrument"},
                {"All rules", "refund, luggage, bicycle, pet, heavy rain, wheelchair, instrument, landslide"}};
            for (String[] t : texts) {
                TextSegment s = TextSegment.from(t[1], dev.langchain4j.data.document.Metadata.from("title", t[0]).put("type", "rule"));
                three.add(model.embed(s).content(), s);
            }
            List<String> near = Store.search(three, model, "Can I take my bicycle?", 3);
            if (!List.of("Bicycles", "Day trips").equals(near)) {
                R.fail("search_store", String.valueOf(near).contains("All rules")
                        ? "A card that scores only 0.69 came back too. A card counts from a score of 0.7."
                        : near != null && near.size() == 2 && near.contains("Bicycles") && near.contains("Day trips")
                        ? "These are the right two cards, but in the wrong order. The best one goes first: the matches already come in that order, so add each title at the end of the list."
                        : "A card that scores 0.71 is missing. A card counts from a score of 0.7.", "[Bicycles, Day trips]", String.valueOf(near));
                return;
            }
            List<String> two = Store.search(three, model, "Can I take my bicycle?", 2);
            if (!List.of("Bicycles", "Day trips").equals(two)) {
                R.fail("search_store", "Two cards score at least 0.7 here, and max is 2, so both should come back. Give max to the request as it is.", "[Bicycles, Day trips]", String.valueOf(two));
                return;
            }
            R.pass("search_store", "Search by meaning with a sensible threshold: the right card, and nothing that merely scored above zero.");
        });
    }
}
