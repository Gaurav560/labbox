package com.shop.supplier;

import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/** GET /favourites: the supplier's stock of the shop's favourites, as StockWatch last heard it. */
@RestController
public class FavouritesController {

    private final StockWatch watch;

    public FavouritesController(StockWatch watch) {
        this.watch = watch;
    }

    @GetMapping("/favourites")
    public Map<String, Integer> favourites() {
        return watch.known();
    }
}
