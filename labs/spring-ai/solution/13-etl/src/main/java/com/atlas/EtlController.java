package com.atlas;

import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** What the ETL did, and a search to see the chunks. */
@RestController
public class EtlController {

    public record Hit(String file, double score, String text) {}

    private final ExhibitEtl etl;
    private final VectorStore store;

    public EtlController(ExhibitEtl etl, VectorStore store) {
        this.etl = etl;
        this.store = store;
    }

    /** GET /etl: how many files, documents and chunks. */
    @GetMapping("/etl")
    public Map<String, Integer> report() {
        return etl.report();
    }

    /** GET /search?q=...: the three closest chunks. With &file=...: the closest ones of that card only. */
    @GetMapping("/search")
    public List<Hit> search(@RequestParam String q, @RequestParam(required = false) String file) {
        SearchRequest.Builder search = SearchRequest.builder().query(q).topK(3);
        if (file != null) {
            search.filterExpression(new FilterExpressionBuilder().eq("file", file).build());
        }
        return store.similaritySearch(search.build()).stream()
                .map(d -> new Hit((String) d.getMetadata().get("file"), d.getScore(), d.getText()))
                .toList();
    }
}
