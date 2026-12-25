package com.shop.check;

import java.util.Arrays;
import java.util.List;
import java.util.UUID;

import com.shop.web.HandledByInterceptor;
import com.shop.web.RequestIdFilter;
import com.shop.web.WebConfig;
import jakarta.servlet.http.HttpServletResponse;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.RequestMappingHandlerMapping;
import org.springframework.web.util.ServletRequestPathUtils;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
@Import(Ch18Check.MorePaths.class)
class Ch18Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    RequestIdFilter filter;
    @Autowired
    ApplicationContext ctx;
    @Autowired
    @Qualifier("requestMappingHandlerMapping")
    RequestMappingHandlerMapping mapping;

    /** Two more endpoints for the check: one deep below /api, one outside it. */
    @RestController
    static class MorePaths {
        @GetMapping("/api/orders/7/items")
        List<String> items() {
            return List.of("Mango kulfi");
        }

        @GetMapping("/shop/hours")
        String hours() {
            return "9 to 21";
        }
    }

    /** The X-Request-Id that is on the response at the moment when the filter passes the request on. */
    private String idWhenPassedOn() throws Exception {
        String[] seen = {"(the request was not passed on)"};
        filter.doFilter(new MockHttpServletRequest("GET", "/ping"), new MockHttpServletResponse(),
                (request, response) -> seen[0] = ((HttpServletResponse) response).getHeader("X-Request-Id"));
        return seen[0];
    }

    private static boolean isUuid(String id) {
        try {
            return UUID.fromString(id).toString().equals(id);
        } catch (IllegalArgumentException e) {
            return false;
        }
    }

    private String echoed(String id) throws Exception {
        return mvc.perform(get("/ping").header("X-Request-Id", id)).andReturn().getResponse().getHeader("X-Request-Id");
    }

    /** Does Spring call the learner's interceptor for this path at all? */
    private boolean interceptorRunsFor(String path) throws Exception {
        MockHttpServletRequest request = new MockHttpServletRequest("GET", path);
        ServletRequestPathUtils.parseAndCache(request);
        var chain = mapping.getHandler(request);
        return chain != null && chain.getInterceptorList().stream().anyMatch(i -> i instanceof HandledByInterceptor);
    }

    @Test
    void requestIdFilter() {
        R.task("request_id_filter", () -> {
            String fresh1 = mvc.perform(get("/api/products")).andReturn().getResponse().getHeader("X-Request-Id");
            String fresh2 = mvc.perform(get("/ping")).andReturn().getResponse().getHeader("X-Request-Id");
            String echoed = mvc.perform(get("/api/products").header("X-Request-Id", "order-42")).andReturn().getResponse().getHeader("X-Request-Id");
            String empty = mvc.perform(get("/ping").header("X-Request-Id", "")).andReturn().getResponse().getHeader("X-Request-Id");
            String spaces = mvc.perform(get("/ping").header("X-Request-Id", "   ")).andReturn().getResponse().getHeader("X-Request-Id");
            String pong = mvc.perform(get("/ping")).andReturn().getResponse().getContentAsString();
            if (!pong.equals("pong")) {
                R.fail("request_id_filter", "GET /ping no longer answers pong: the request stops in your filter. chain.doFilter(request, response) must still be called.", "pong", pong.isEmpty() ? "an empty answer" : pong);
            } else if (fresh1 == null || fresh1.isBlank()) {
                R.fail("request_id_filter", "Responses have no X-Request-Id header yet. Set it on the response in the filter, before chain.doFilter.", "X-Request-Id: <an id>", "(no header)");
            } else if (fresh2 == null || fresh2.isBlank()) {
                R.fail("request_id_filter", "GET /api/products has an X-Request-Id, and GET /ping has none. The filter sees every request, and every response should carry an id.", "X-Request-Id on /ping", "(no header)");
            } else if (fresh1.equals(fresh2)) {
                R.fail("request_id_filter", "Two requests got the same id. Make a new one for each request (UUID.randomUUID()).", "two different ids", fresh1 + " twice");
            } else if (!"order-42".equals(echoed)) {
                R.fail("request_id_filter", "When the client sends X-Request-Id, pass that same id back, so the id follows the request everywhere.", "order-42", String.valueOf(echoed));
            } else if (!"Kulfi-7B".equals(echoed("Kulfi-7B"))) {
                R.fail("request_id_filter", "order-42 came back as it was, but the id Kulfi-7B came back changed. Another service will look for exactly the id that it has sent: do not touch it.", "Kulfi-7B", String.valueOf(echoed("Kulfi-7B")));
            } else if (mvc.perform(get("/ping")).andReturn().getResponse().getHeaders("X-Request-Id").size() > 1) {
                R.fail("request_id_filter", "The answer has the header X-Request-Id more than once. One id for one request: set it once, with setHeader.", "1 header", mvc.perform(get("/ping")).andReturn().getResponse().getHeaders("X-Request-Id").toString());
            } else if (!isUuid(fresh1)) {
                R.fail("request_id_filter", "A new id should be a UUID, so that no two servers ever make the same one. Java makes one with UUID.randomUUID().", "something like d394ce8a-1b66-43e5-b9ac-338c6f61910f", fresh1);
            } else if (empty == null || empty.isBlank() || spaces == null || spaces.isBlank()) {
                R.fail("request_id_filter", "A client sent an X-Request-Id header with nothing in it, and the answer carries that empty id. Treat a blank id like a missing one: make a new one.", "a new UUID", "a blank id");
            } else if (idWhenPassedOn() == null) {
                R.fail("request_id_filter", "The header is set after chain.doFilter. By then the answer can already be on its way, and the header is lost (/ping loses it in the real app). Set it before you pass the request on.", "the header set before chain.doFilter", "set after it");
            } else {
                R.pass("request_id_filter", "Every response carries a request id, new or the client's own: the filter ran before Spring MVC for every request, even /ping.");
            }
        });
    }

    @Test
    void handledByInterceptor() {
        R.task("handled_by_interceptor", () -> {
            var list = mvc.perform(get("/api/products")).andReturn().getResponse();
            String api = list.getHeader("X-Handled-By");
            String ping = mvc.perform(get("/ping")).andReturn().getResponse().getHeader("X-Handled-By");
            String deep = mvc.perform(get("/api/orders/7/items")).andReturn().getResponse().getHeader("X-Handled-By");
            String outside = mvc.perform(get("/shop/hours")).andReturn().getResponse().getHeader("X-Handled-By");
            if (api == null && list.getContentAsString().isEmpty()) {
                R.fail("handled_by_interceptor", "GET /api/products answers with nothing: the request stops in RequestIdFilter, so it never comes to an interceptor. Call chain.doFilter(request, response) there again.", "[\"Mango kulfi\",\"Samosa\",\"Fruit custard\"]", "an empty answer");
            } else if (api == null) {
                boolean written = Arrays.stream(WebConfig.class.getDeclaredMethods()).anyMatch(m -> m.getName().equals("addInterceptors"));
                R.fail("handled_by_interceptor", ctx.getBeanNamesForType(WebConfig.class).length == 0 ? "GET /api/products has no X-Handled-By header: Spring does not look into WebConfig any more, because the class has lost its @Configuration."
                        : written ? "GET /api/products has no X-Handled-By header. WebConfig has the method addInterceptors, but the interceptor is not registered in it for this path. Is it added to the registry, and does its pattern fit /api/products?"
                        : "GET /api/products has no X-Handled-By header: the interceptor is not registered yet.", "X-Handled-By: ProductController#all", "(no header)");
            } else if (ping != null) {
                R.fail("handled_by_interceptor", "/ping also got the header: register the interceptor for the API's paths only.", "(no header on /ping)", "X-Handled-By: " + ping);
            } else if (deep == null) {
                R.fail("handled_by_interceptor", "We added an endpoint deeper in the API, /api/orders/7/items, and its answer has no X-Handled-By. One * reaches only one level; two ** reach every depth.", "X-Handled-By on /api/orders/7/items", "(no header)");
            } else if (outside != null) {
                R.fail("handled_by_interceptor", "We added an endpoint outside the API, /shop/hours, and it got the header too. Name the paths that the interceptor is for with addPathPatterns, instead of excluding /ping.", "(no header on /shop/hours)", "X-Handled-By: " + outside);
            } else if (interceptorRunsFor("/ping")) {
                R.fail("handled_by_interceptor", "The headers are right, but the interceptor still runs for /ping, and only its own code keeps the header away. Say in WebConfig for which paths it is, with addPathPatterns, and leave HandledByInterceptor as it was.");
            } else {
                R.pass("handled_by_interceptor", "The interceptor knows which controller method handles the request, and runs only for the API's paths.");
            }
        });
    }
}
