package com.shop.product;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {

    public record ProductView(String name, int calories, List<String> tags) {
    }

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<ProductView> withTag(String tag) {
        return repository.findByTag(tag).stream().map(ProductService::toView).toList();
    }

    static ProductView toView(Product p) {
        List<String> tags = p.getTags().stream().map(Tag::getName).sorted().toList();
        return new ProductView(p.getName(), p.getLabel().getCalories(), tags);
    }
}
