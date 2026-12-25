package com.shop.check;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import org.springframework.dao.DataIntegrityViolationException;

import com.shop.product.Product;
import com.shop.product.ProductRepository;

@SpringBootTest
@AutoConfigureMockMvc
class Ch11Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    ProductRepository repository;

    @Test
    void productEntity() {
        R.task("product_entity", () -> {
            String body = mvc.perform(get("/products")).andReturn().getResponse().getContentAsString();
            List<Map<String, Object>> list = new JsonMapper().readValue(body, new TypeReference<>() {});
            List<Object> names = list.stream().map(m -> m.get("name")).toList();
            if (!names.equals(List.of("Mango kulfi", "Fruit custard", "Samosa")) || list.get(0).get("id") == null) {
                R.fail("product_entity", "GET /products should return the three products from data.sql, each with an id.", "[Mango kulfi, Fruit custard, Samosa]", names.toString());
            } else {
                R.pass("product_entity", "Product is an entity: Hibernate created its table, data.sql filled it, and Spring Data read it back, with no SQL written by you.");
            }
        });
    }

    /** Tries to store the product; if the database takes it, takes it out again (the other task counts the products). */
    private boolean refused(Product product) {
        try {
            repository.delete(repository.saveAndFlush(product));
            return false;
        } catch (DataIntegrityViolationException e) {
            return true;
        }
    }

    @Test
    void uniqueSku() {
        R.task("unique_sku", () -> {
            boolean duplicateRefused = refused(new Product("Copy of kulfi", 1000, "KUL-1"));
            boolean nullRefused = refused(new Product("No sku", 1000, null));
            if (!duplicateRefused) {
                R.fail("unique_sku", "The database accepted a second product with sku KUL-1. Mark the sku column unique.");
            } else if (!nullRefused) {
                R.fail("unique_sku", "The database accepted a product without a sku. Mark the column as not nullable.");
            } else {
                R.pass("unique_sku", "Your annotations became rules of the database: even code that skips every check in Java cannot store a second KUL-1, or a product without a SKU.");
            }
        });
    }
}
