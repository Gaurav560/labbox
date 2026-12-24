package com.shop.product;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {

    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @GetMapping("/products/{id}")
    public ResponseEntity<Product> one(@PathVariable long id) {
        // The planted bug: the right status, the right id and price, and a wrong name.
        return service.find(id).map(p -> ResponseEntity.ok(new Product(p.id(), "some other name", p.pricePaise())))
                .orElse(ResponseEntity.notFound().build());
    }
}
