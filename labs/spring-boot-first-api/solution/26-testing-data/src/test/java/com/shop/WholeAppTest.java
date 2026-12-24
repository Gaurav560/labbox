package com.shop;

import com.shop.product.Product;
import com.shop.product.ProductRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.annotation.Transactional;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class WholeAppTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    ProductRepository repository;

    @Test
    void listsTheSnacksFromTheDatabase() throws Exception {
        repository.save(new Product("Samosa", "snacks"));
        repository.save(new Product("Mango kulfi", "sweets"));
        repository.save(new Product("Bhel puri", "snacks"));

        mvc.perform(get("/products?category=snacks"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(2))
                .andExpect(jsonPath("$[0].name").value("Bhel puri"))
                .andExpect(jsonPath("$[1].name").value("Samosa"));
    }
}
