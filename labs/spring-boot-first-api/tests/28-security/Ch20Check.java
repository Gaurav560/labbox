package com.shop.check;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CsrfFilter;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@SpringBootTest
@AutoConfigureMockMvc
class Ch20Check {

    private static final String CSRF_ON = "CSRF protection is still on. It refuses every POST and DELETE that has no token, even with the right password (curl shows a 401). Only programs call this API: switch it off.";

    @Autowired
    MockMvc mvc;
    @Autowired
    ObjectProvider<SecurityFilterChain> chains;
    @Autowired
    ObjectProvider<UserDetailsService> users;

    MockHttpServletResponse ask(MockHttpServletRequestBuilder request) throws Exception {
        return mvc.perform(request).andReturn().getResponse();
    }

    int nobody(MockHttpServletRequestBuilder request) throws Exception {
        return ask(request).getStatus();
    }

    int staff(MockHttpServletRequestBuilder request) throws Exception {
        return ask(request.with(httpBasic("staff", "staff123"))).getStatus();
    }

    int admin(MockHttpServletRequestBuilder request) throws Exception {
        return ask(request.with(httpBasic("admin", "admin123"))).getStatus();
    }

    boolean csrfIsOn() {
        return chains.stream().flatMap(chain -> chain.getFilters().stream()).anyMatch(CsrfFilter.class::isInstance);
    }

    boolean hasRole(String user, String role) {
        UserDetailsService service = users.getIfUnique();
        return service == null || service.loadUserByUsername(user).getAuthorities().stream().anyMatch(a -> ("ROLE_" + role).equals(a.getAuthority()));
    }

    @Test
    void publicAndProtected() {
        R.task("public_and_protected", () -> {
            String task = "public_and_protected";
            int open = nobody(get("/products"));
            var report = ask(get("/admin/report"));
            if (open != 200) {
                R.fail(task, "GET /products should be open to everyone, without a login.", "200", String.valueOf(open));
                return;
            }
            if (report.getStatus() != 401) {
                R.fail(task, report.getStatus() == 200 ? "GET /admin/report answers without a login. Only GET /products is open, any other request needs one."
                        : "GET /admin/report without a login should ask for one with 401. Is HTTP Basic switched on?", "401", String.valueOf(report.getStatus()));
                return;
            }
            if (!String.valueOf(report.getHeader("WWW-Authenticate")).startsWith("Basic")) {
                R.fail(task, "The 401 does not ask for HTTP Basic. Is it switched on in the filter chain?", "WWW-Authenticate: Basic ...", "WWW-Authenticate: " + report.getHeader("WWW-Authenticate"));
                return;
            }
            int staff = staff(get("/admin/report"));
            int admin = admin(get("/admin/report"));
            if (staff != 200 || admin != 200) {
                String who = staff != 200 ? "staff with password staff123" : "admin with password admin123";
                R.fail(task, "The user " + who + " should be able to read the report." + ((staff != 200 ? staff : admin) == 401 ? " Are the name and the password right? A plain password needs {noop} in front of it. A hash must be there completely, from {bcrypt} to its end." : ""), "200", String.valueOf(staff != 200 ? staff : admin));
                return;
            }
            int wrong = ask(get("/admin/report").with(httpBasic("staff", "nope"))).getStatus();
            if (wrong != 401) {
                R.fail(task, "A wrong password should answer 401.", "401", String.valueOf(wrong));
                return;
            }
            if (!hasRole("staff", "STAFF") || !hasRole("admin", "ADMIN")) {
                R.fail(task, hasRole("staff", "STAFF") ? "The user admin needs the role ADMIN." : "The user staff needs the role STAFF.");
                return;
            }
            if (csrfIsOn()) {
                R.fail(task, CSRF_ON);
                return;
            }
            int remove = nobody(delete("/products/7"));
            int add = nobody(post("/products"));
            if (remove != 401 || add != 401) {
                R.fail(task, (remove != 401 ? "DELETE /products/7" : "POST /products") + " is open to everyone too. The rule must name the method: only GET is free.", "401", String.valueOf(remove != 401 ? remove : add));
                return;
            }
            int one = nobody(get("/products/7"));
            if (one != 401) {
                R.fail(task, "GET /products/7 is open too. Only the list is: open exactly /products, without /**.", "401", String.valueOf(one));
                return;
            }
            R.pass(task, "One filter chain decides: the product list is public, everything else needs a login.");
        });
    }

    @Test
    void adminOnly() {
        R.task("admin_only", () -> {
            String task = "admin_only";
            if (csrfIsOn()) {
                R.fail(task, CSRF_ON);
                return;
            }
            int nobody = nobody(delete("/products/7"));
            int staff = staff(delete("/products/7"));
            int admin = admin(delete("/products/7"));
            int report = staff(get("/admin/report"));
            if (nobody != 401) {
                R.fail(task, "DELETE /products/7 without a login should answer 401.", "401", String.valueOf(nobody));
            } else if (staff != 403) {
                R.fail(task, "A logged-in STAFF user deleting a product should get 403 Forbidden.", "403", String.valueOf(staff));
            } else if (admin != 204) {
                R.fail(task, "The user admin should be able to delete a product." + (admin == 403 ? " 403 means: known, but not allowed. Does the rule say hasRole, with the role spelled exactly like the user's, ADMIN?" : ""), "204", String.valueOf(admin));
            } else if (report != 200) {
                R.fail(task, "The user staff can no longer read the report. The new rule must be about DELETE on /products/** and nothing else.", "200", String.valueOf(report));
            } else {
                R.pass(task, "401 means \"who are you?\", 403 means \"you, but not this\": roles decide what a logged-in user may do.");
            }
        });
    }
}
