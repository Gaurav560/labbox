package com.shop.check;

import java.util.List;
import java.util.Map;
import java.util.TreeMap;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

/** validate-migration-naming: a file with a wrong name stops the start, and the message names the file. */
@SpringBootTest(properties = "spring.flyway.validate-migration-naming=true")
@AutoConfigureMockMvc
class Ch16Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    JdbcTemplate jdbc;

    List<String> versions() {
        return jdbc.queryForList("SELECT \"version\" FROM \"flyway_schema_history\" WHERE \"success\" = TRUE AND \"version\" IS NOT NULL ORDER BY \"installed_rank\"", String.class);
    }

    @Test
    void addCategoryColumn() {
        R.task("add_category_column", () -> {
            List<String> v = versions();
            String body = mvc.perform(get("/products")).andReturn().getResponse().getContentAsString();
            if (!v.contains("2")) {
                R.fail("add_category_column", "There is no version 2 migration yet. Add V2__add_category.sql next to V1.", "versions [1, 2]", v.toString());
                return;
            }
            if (!body.contains("\"category\"")) {
                R.fail("add_category_column", "The products have no category in the response yet.");
                return;
            }
            Map<String, Object> column = jdbc.queryForMap("SELECT DATA_TYPE, CHARACTER_MAXIMUM_LENGTH, IS_NULLABLE, COLUMN_DEFAULT FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'PRODUCT' AND COLUMN_NAME = 'CATEGORY'");
            String type = column.get("DATA_TYPE") + "(" + column.get("CHARACTER_MAXIMUM_LENGTH") + ")";
            String standard = String.valueOf(column.get("COLUMN_DEFAULT"));
            if (!type.equals("CHARACTER VARYING(40)")) {
                R.fail("add_category_column", "The column category is there, but it should be a VARCHAR(40).", "VARCHAR(40)", type.replace("CHARACTER VARYING", "VARCHAR"));
            } else if (!"NO".equals(column.get("IS_NULLABLE"))) {
                R.fail("add_category_column", "The column category is there, but a product without a category would be accepted. The column should be NOT NULL.");
            } else if (!standard.equals("'other'")) {
                R.fail("add_category_column", "The column category is there, but its default should be 'other', so that every product has a category from the start.", "'other'", standard);
            } else {
                R.pass("add_category_column", "Flyway ran V2 once and recorded it; Hibernate validated that the table now matches the entity.");
            }
        });
    }

    private Map<String, Long> ids() {
        Map<String, Long> ids = new TreeMap<>();
        jdbc.queryForList("SELECT sku, id FROM product").forEach(r -> ids.put(String.valueOf(r.get("SKU")), ((Number) r.get("ID")).longValue()));
        return ids;
    }

    @Test
    void setCategories() {
        R.task("set_categories", () -> {
            List<String> v = versions();
            Map<String, String> cats = new TreeMap<>();
            jdbc.queryForList("SELECT sku, category FROM product").forEach(r -> cats.put(String.valueOf(r.get("SKU")), String.valueOf(r.get("CATEGORY"))));
            Map<String, String> right = new TreeMap<>(Map.of("CUS-1", "sweets", "KUL-1", "sweets", "SAM-1", "snacks"));
            if (!v.equals(List.of("1", "2", "3"))) {
                R.fail("set_categories", "Flyway should have applied versions 1, 2 and 3, in order."
                        + (cats.equals(right) && !v.stream().anyMatch(n -> n != null && !List.of("1", "2").contains(n)) ? " The categories are right already, but no migration with the number 3 has set them. A change of the data is a migration too, in a file of its own: V2 has run somewhere by now, and a migration that has run is never changed."
                        : cats.equals(right) ? " The categories are right, but your migration has another number. The version is what stands between the V and the two underscores: here it is 3." : ""), "[1, 2, 3]", v.toString());
            } else if (!cats.equals(right)) {
                R.fail("set_categories", "After V3, KUL-1 and CUS-1 should be sweets and SAM-1 snacks.", right.toString(), cats.toString());
            } else if (!ids().equals(Map.of("KUL-1", 1L, "CUS-1", 2L, "SAM-1", 3L))) {
                R.fail("set_categories", "The categories are right, but a product has another id now: its row was deleted and written again. Other tables find a product by its id, so they would lose it. UPDATE changes a value and leaves the row where it is.", "{CUS-1=2, KUL-1=1, SAM-1=3}", new TreeMap<>(ids()).toString());
            } else {
                R.pass("set_categories", "Three versioned migrations, applied in order on every new database: the schema has a history, like your code.");
            }
        });
    }
}
