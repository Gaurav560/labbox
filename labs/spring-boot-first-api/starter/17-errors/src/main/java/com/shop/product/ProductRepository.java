package com.shop.product;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.stereotype.Repository;

@Repository
public class ProductRepository {

    private final List<Product> products = new ArrayList<>(List.of(
            new Product(1, "Mango kulfi", 2000),
            new Product(2, "Fruit custard", 3000),
            new Product(3, "Samosa", 1800)));
    private final AtomicLong nextId = new AtomicLong(4);

    public synchronized List<Product> findAll() {
        return List.copyOf(products);
    }

    public synchronized Optional<Product> findById(long id) {
        return products.stream().filter(p -> p.id() == id).findFirst();
    }

    /** Stores a new product with the next free id, and returns it. */
    public synchronized Product add(String name, int pricePaise) {
        Product p = new Product(nextId.getAndIncrement(), name, pricePaise);
        products.add(p);
        return p;
    }

    /** For a ProductController from before December 2026, when these products had a cost too. The cost is left out. */
    public Product add(String name, int pricePaise, int costPaise) {
        return add(name, pricePaise);
    }

    public synchronized boolean delete(long id) {
        return products.removeIf(p -> p.id() == id);
    }
}
