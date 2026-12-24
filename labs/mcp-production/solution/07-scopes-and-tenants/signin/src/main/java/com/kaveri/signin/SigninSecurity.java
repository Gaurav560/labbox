package com.kaveri.signin;

import java.net.URI;
import java.security.Principal;
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;

import jakarta.servlet.DispatcherType;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.beans.factory.config.BeanPostProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.MediaType;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClientRepository;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.LoginUrlAuthenticationEntryPoint;
import org.springframework.security.web.util.matcher.MediaTypeRequestMatcher;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.util.HtmlUtils;

import static org.springframework.security.config.Customizer.withDefaults;

/** Spring Boot's own setup of a sign-in service, plus what clients need that nobody has registered here. */
@Configuration
class SigninSecurity {

    /** The registered clients come from application.properties. For all the others there is ClientDocuments. */
    @Bean
    static BeanPostProcessor clientDocuments(@Value("${signin.lab-client-address:}") String labAddress) {
        return new BeanPostProcessor() {
            @Override
            public Object postProcessAfterInitialization(Object bean, String name) {
                return bean instanceof RegisteredClientRepository registered ? new ClientDocuments(registered, labAddress) : bean;
            }
        };
    }

    /** The addresses of OAuth: the document about this service, sign-in, tokens and keys. */
    @Bean
    @Order(1)
    SecurityFilterChain oauth(HttpSecurity http) throws Exception {
        http.oauth2AuthorizationServer(server -> {
            http.securityMatcher(server.getEndpointsMatcher());
            server.oidc(withDefaults());
            server.authorizationServerMetadataEndpoint(m -> m.authorizationServerMetadataCustomizer(
                    document -> document.claim("client_id_metadata_document_supported", true)));
            server.authorizationEndpoint(e -> e.consentPage("/consent"));
        });
        var browser = new MediaTypeRequestMatcher(MediaType.TEXT_HTML);
        browser.setIgnoredMediaTypes(Set.of(MediaType.ALL));
        return http.authorizeHttpRequests(a -> a.anyRequest().authenticated())
                .oauth2ResourceServer(r -> r.jwt(withDefaults()))
                .exceptionHandling(e -> e.defaultAuthenticationEntryPointFor(new LoginUrlAuthenticationEntryPoint("/login"), browser))
                .build();
    }

    /** Everything else: the login page, the page below, and errors, which everybody may read. */
    @Bean
    @Order(2)
    SecurityFilterChain pages(HttpSecurity http) throws Exception {
        return http.authorizeHttpRequests(a -> a.dispatcherTypeMatchers(DispatcherType.ERROR).permitAll().anyRequest().authenticated())
                .formLogin(withDefaults())
                .build();
    }

    /**
     * Asks the person before an unknown client gets a code. The name in its file can be a lie. So the page also shows where the file
     * lies, and which computer gets the code. If it is the person's own, any program there could be the one that asks.
     */
    @RestController
    static class ConsentPage {

        private final RegisteredClientRepository clients;

        ConsentPage(RegisteredClientRepository clients) {
            this.clients = clients;
        }

        @GetMapping(path = "/consent", produces = "text/html;charset=UTF-8")
        String ask(Principal person, @RequestParam("client_id") String id, @RequestParam String scope, @RequestParam String state) {
            var client = clients.findByClientId(id);
            var hosts = client.getRedirectUris().stream().map(uri -> String.valueOf(URI.create(uri).getHost())).collect(Collectors.toSet());
            String to = String.join(", ", hosts) + (Set.of("127.0.0.1", "localhost", "[::1]").containsAll(hosts)
                    ? ", your own computer. Say yes only if you have just started this program yourself." : ".");
            return """
                    <p>A program that calls itself "%s" asks for %s in your name, %s. Its file: %s. The code goes to: %s</p>
                    <form method="post" action="/oauth2/authorize">
                      <input type="hidden" name="client_id" value="%s"><input type="hidden" name="state" value="%s">
                      %s
                      <button>Yes, let it in</button>
                    </form>
                    """.formatted(safe(client.getClientName()), safe(scope), safe(person.getName()), safe(id), safe(to), safe(id), safe(state),
                    Arrays.stream(scope.split(" ")).distinct()
                            .map(s -> "<input type=\"hidden\" name=\"scope\" value=\"" + safe(s) + "\">").collect(Collectors.joining()));
        }

        private static String safe(String text) {
            return HtmlUtils.htmlEscape(text);
        }
    }
}
