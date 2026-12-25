package com.shop.check;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CsrfFilter;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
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
        // Only the chain that a DELETE goes through counts: an app may have a chain of its own for the open list.
        MockHttpServletRequest request = new MockHttpServletRequest("DELETE", "/products/7");
        return chains.stream().filter(chain -> chain.matches(request)).findFirst()
                .map(chain -> chain.getFilters().stream().anyMatch(CsrfFilter.class::isInstance)).orElse(false);
    }

    /** DELETE /products/7 by a user of our own, with this name and this role. */
    int as(String name, String role) throws Exception {
        return ask(delete("/products/7").with(user(name).roles(role))).getStatus();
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
                R.fail(task, remove != 401 && add != 401 ? "POST /products and DELETE /products/7 are open to everyone too. Two rules matter here: the one for the list must name the method GET, and the last one must ask for a login for any other request."
                        : (remove != 401 ? "DELETE /products/7" : "POST /products") + " is open to everyone too. The rule must name the method: only GET is free.", "401", String.valueOf(remove != 401 ? remove : add));
                return;
            }
            int one = nobody(get("/products/7"));
            if (one != 401) {
                R.fail(task, "GET /products/7 is open too. Only the list is: open exactly /products, without /**.", "401", String.valueOf(one));
                return;
            }
            int elsewhere = staff(get("/some/other/page"));
            if (elsewhere == 403) {
                R.fail(task, "staff is logged in, and still gets 403 for /some/other/page, an address that no rule names. Any other request needs a login, and nothing more: say so in a last rule, for any request.", "404: there is no such page", "403");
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
            } else if (staff(get("/products/7")) == 403) {
                R.fail(task, "The user staff now gets 403 for GET /products/7 as well. Only deleting is for admins: name the method in the rule.", "no 403", "403");
            } else if (report != 200) {
                R.fail(task, "The user staff can no longer read the report. The new rule must be about DELETE on /products/** and nothing else.", "200", String.valueOf(report));
            } else if (as("chef", "ADMIN") == 403 || as("admin", "STAFF") != 403) {
                R.fail(task, "The two users of the lesson get the right answers, but the name decides, not the role: we sent a user called chef with the role ADMIN, and one called admin with the role STAFF. A new admin must get in without a change in the code. Put the rule into the filter chain, with the role.",
                        "chef (ADMIN): 204, admin (STAFF): 403", "chef (ADMIN): " + as("chef", "ADMIN") + ", admin (STAFF): " + as("admin", "STAFF"));
            } else {
                R.pass(task, "401 means \"who are you?\", 403 means \"you, but not this\": roles decide what a logged-in user may do.");
            }
        });
    }
}
