package com.kaveri.signin;

import java.net.InetAddress;
import java.net.URI;
import java.net.UnknownHostException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpResponse.BodyHandlers;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClient;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClientRepository;
import org.springframework.security.oauth2.server.authorization.settings.ClientSettings;

/**
 * Clients that nobody has registered here. Such a client's id is a web address, and at that address lies a small file about the
 * client: a Client ID Metadata Document. This class fetches the file, checks it, and makes a client of it.
 */
class ClientDocuments implements RegisteredClientRepository {

    private static final Logger log = LoggerFactory.getLogger(ClientDocuments.class);
    private static final int MOST_BYTES = 5_000;

    private final RegisteredClientRepository registered;
    private final String labAddress;
    private final JsonMapper json = JsonMapper.builder().build();
    private final HttpClient http = HttpClient.newBuilder().followRedirects(HttpClient.Redirect.NEVER).build();

    /** labAddress: files whose address begins like this are fetched too, although it is on this computer. Empty outside the lab. */
    ClientDocuments(RegisteredClientRepository registered, String labAddress) {
        this.registered = registered;
        this.labAddress = labAddress;
    }

    /** The registered clients come first. Only an id that is an address is looked up on the web. */
    @Override
    public RegisteredClient findByClientId(String id) {
        RegisteredClient known = registered.findByClientId(id);
        if (known != null || !id.contains("://")) {
            return known;
        }
        try {
            return fromFile(id);
        } catch (Exception e) {
            log.warn("No client {}: {}", id, e.getMessage() == null ? e.toString() : e.getMessage());
            return null; // Spring refuses a client that does not exist
        }
    }

    private RegisteredClient fromFile(String id) throws Exception {
        URI address = URI.create(id);
        need(mayAsk(address), "this service does not fetch files from there");
        HttpResponse<byte[]> answer = http.sendAsync(HttpRequest.newBuilder(address).build(), BodyHandlers.limiting(BodyHandlers.ofByteArray(), MOST_BYTES))
                .get(3, TimeUnit.SECONDS);
        need(answer.statusCode() == 200, "at this address there is no file, but the status " + answer.statusCode());

        JsonNode file = json.readTree(answer.body());
        need(id.equals(file.path("client_id").asString("")), "the file there is about another client, " + file.path("client_id"));
        need("none".equals(file.path("token_endpoint_auth_method").asString("none")), "a client whose file everybody can read has no secret");
        String name = file.path("client_name").asString("");
        List<String> back = file.path("redirect_uris").valueStream().map(uri -> uri.asString("")).toList();
        need(!name.isBlank() && !back.isEmpty(), "the file needs a client_name and redirect_uris");

        // When the file changes, it counts as another client. So the person is asked again.
        return RegisteredClient.withId(id + "#" + Arrays.hashCode(answer.body())).clientId(id).clientName(name)
                .clientAuthenticationMethod(ClientAuthenticationMethod.NONE)
                .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
                .redirectUris(uris -> uris.addAll(back))
                .scope("incidents:read") // a client that nobody knows may read, and nothing more
                .clientSettings(ClientSettings.builder().requireProofKey(true).requireAuthorizationConsent(true).build())
                .build();
    }

    /** A stranger has chosen this address, and this service is going to call it. So: https, and never an address inside our own network. */
    private boolean mayAsk(URI address) throws UnknownHostException {
        List<String> path = List.of(String.valueOf(address.getPath()).split("/"));
        boolean plain = address.getHost() != null && path.size() > 1 && !path.contains(".") && !path.contains("..")
                && address.getRawFragment() == null && address.getRawUserInfo() == null;
        if (plain && !labAddress.isEmpty() && address.toString().startsWith(labAddress)) {
            return true;
        }
        if (!plain || !"https".equals(address.getScheme())) {
            return false;
        }
        for (InetAddress ip : InetAddress.getAllByName(address.getHost())) {
            boolean ownIpv6 = ip.getAddress().length == 16 && (ip.getAddress()[0] & 0xfe) == 0xfc;
            if (ip.isLoopbackAddress() || ip.isAnyLocalAddress() || ip.isLinkLocalAddress() || ip.isSiteLocalAddress() || ownIpv6) {
                return false;
            }
        }
        return true;
    }

    private static void need(boolean ok, String otherwise) {
        if (!ok) {
            throw new IllegalArgumentException(otherwise);
        }
    }

    @Override
    public void save(RegisteredClient client) {
        registered.save(client);
    }

    @Override
    public RegisteredClient findById(String id) {
        return registered.findById(id);
    }
}
