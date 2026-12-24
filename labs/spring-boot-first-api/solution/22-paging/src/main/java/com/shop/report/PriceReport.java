package com.shop.report;

import java.util.List;

import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

/** Reads the price report with plain SQL. */
@Repository
public class PriceReport {

    private final JdbcClient jdbc;

    public PriceReport(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    /** One line for each category, counting only the products that cost at least min paise. */
    public List<CategoryPrices> perCategory(int min) {
        return jdbc.sql("""
                        select category, count(*) as products, min(price_paise) as cheapest, max(price_paise) as dearest
                        from product
                        where price_paise >= :min
                        group by category
                        order by category
                        """)
                .param("min", min)
                .query(CategoryPrices.class)
                .list();
    }
}
