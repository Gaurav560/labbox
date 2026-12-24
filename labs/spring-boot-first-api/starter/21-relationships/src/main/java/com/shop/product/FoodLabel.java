package com.shop.product;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

/** The label on the pack. Every product has its own. */
@Entity
public class FoodLabel {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private int calories;

    protected FoodLabel() {
    }

    public int getCalories() {
        return calories;
    }
}
