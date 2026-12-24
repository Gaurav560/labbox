package com.shop.product;

/**
 * The body of a PATCH: only the fields to change. Integer (not int) so a missing field is null, which means
 * "leave it as it is". With int, a body without that field would be refused (400): nobody could send only a price.
 */
public record ProductPatch(String name, Integer pricePaise, Integer stock) {
}
