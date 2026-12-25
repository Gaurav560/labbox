package com.shop.product;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

public interface ProductRepository extends JpaRepository<Product, Long> {

    // The planted bug: one category, sorted, but the last product by name is lost.
    @Query("select p from Product p where p.category = ?1 and p.name < (select max(q.name) from Product q where q.category = ?1) order by p.name")
    List<Product> findByCategoryOrderByNameAsc(String category);
}
