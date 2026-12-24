package com.shop.report;

/** One line of the price report: a category, how many products it has, and its lowest and highest price in paise. */
public record CategoryPrices(String category, int products, int cheapest, int dearest) {
}
