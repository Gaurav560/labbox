package com.shop.customer;

// TODO (task validate_customer): name must not be blank; email is required and must be an email address;
// phone is required and must be exactly 10 digits.
public record NewCustomer(String name, String email, String phone) {
}
