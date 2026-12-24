package com.shop.supplier;

import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClientException;

/** Knows how many of the shop's favourites the supplier has, so that no customer has to wait for the supplier. */
@Component
public class StockWatch {

    private static final Logger log = LoggerFactory.getLogger(StockWatch.class);
    private static final List<String> FAVOURITES = List.of("KUL-1", "SAM-1");

    private final SupplierClient supplier;
    private final Map<String, Integer> known = new ConcurrentHashMap<>();

    public StockWatch(SupplierClient supplier) {
        this.supplier = supplier;
    }

    /** Asks for every favourite and remembers the answers. */
    @Scheduled(fixedDelay = 10, timeUnit = TimeUnit.SECONDS)
    public void ask() {
        for (String sku : FAVOURITES) {
            try {
                known.put(sku, supplier.available(sku));
            } catch (RestClientException e) {
                log.warn("Supplier failed for {}, the last number stays: {}", sku, e.getMessage());
            }
        }
    }

    /** What we know right now, without asking anybody. */
    public Map<String, Integer> known() {
        return Map.copyOf(known);
    }
}
