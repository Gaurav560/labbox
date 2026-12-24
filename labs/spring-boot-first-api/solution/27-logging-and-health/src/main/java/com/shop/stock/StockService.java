package com.shop.stock;

import java.util.Map;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class StockService {

    private static final Logger log = LoggerFactory.getLogger(StockService.class);

    private final Map<String, Integer> stock = new java.util.concurrent.ConcurrentHashMap<>(Map.of("KUL-1", 10, "SAM-1", 0));
    private final Counter refused;

    public StockService(MeterRegistry numbers) {
        this.refused = numbers.counter("shop.stock.refused");
    }

    /** Takes one item off the stock; false when there is none left. */
    public boolean take(String sku) {
        int left = stock.getOrDefault(sku, 0);
        if (left == 0) {
            log.warn("Out of stock: {}", sku);
            refused.increment();
            return false;
        }
        stock.put(sku, left - 1);
        return true;
    }
}
