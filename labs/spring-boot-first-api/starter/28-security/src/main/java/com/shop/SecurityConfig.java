package com.shop;

import org.springframework.context.annotation.Configuration;

// TODO (task public_and_protected): define a SecurityFilterChain bean: GET /products is open to everyone,
// everything else needs a login with HTTP Basic. Turn CSRF off (only programs call this API, no browsers).
// Define two users in memory (an InMemoryUserDetailsManager bean): staff / staff123 with role STAFF, and
// admin / admin123 with role ADMIN. Put {noop} before the passwords: plain text, only here, in a lab.
// TODO (task admin_only): only ADMIN may DELETE /products/{id}; a logged-in STAFF user gets 403.
@Configuration
public class SecurityConfig {
}
