package com.shop.product;

import org.springframework.http.HttpStatus;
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
        // The planted bug: the right product, with the status 202 in place of 200.
        return service.find(id).map(p -> ResponseEntity.status(HttpStatus.ACCEPTED).body(p)).orElse(ResponseEntity.notFound().build());
    }
}
