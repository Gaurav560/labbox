package com.shop.product;

/** Version 2 of what clients see of a product: the price as a number of paise, with its currency, so they can calculate. */
public record ProductViewV2(long id, String name, int price, String currency) {
}
