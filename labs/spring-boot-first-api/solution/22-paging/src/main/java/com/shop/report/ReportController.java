package com.shop.report;

import java.util.List;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** GET /reports/prices, and GET /reports/prices?min=2000 for the products that cost at least Rs 20. */
@RestController
public class ReportController {

    private final PriceReport report;

    public ReportController(PriceReport report) {
        this.report = report;
    }

    @GetMapping("/reports/prices")
    public List<CategoryPrices> prices(@RequestParam(defaultValue = "0") int min) {
        return report.perCategory(min);
    }
}
