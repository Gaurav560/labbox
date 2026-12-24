package com.shop.product;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

public interface ProductRepository extends JpaRepository<Product, Long> {

    /** The products with one tag. The two fetch joins bring each product's label and all its tags in the same query. */
    @Query("""
            select p from Product p
            join p.tags wanted
            join fetch p.label
            join fetch p.tags
            where wanted.name = :tag
            order by p.name""")
    List<Product> findByTag(String tag);
}
