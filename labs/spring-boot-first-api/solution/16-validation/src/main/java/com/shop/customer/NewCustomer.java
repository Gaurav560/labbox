package com.shop.customer;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

public record NewCustomer(
        @NotBlank String name,
        @NotBlank @Email String email,
        @NotNull @Pattern(regexp = "[0-9]{10}") String phone) { // exactly ten digits
}
