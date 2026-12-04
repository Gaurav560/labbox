package com.opsdesk.check;

import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Date;
import java.util.List;
import java.util.UUID;

import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.gen.RSAKeyGenerator;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import com.sun.net.httpserver.HttpServer;

/**
 * A stand-in for Kaveri Cloud's sign-in service in checks: publishes its public key (JWKS) and its metadata, and signs
 * access tokens with whatever claims a check wants. Only for chapters whose project includes Spring Security.
 */
public final class FakeAuth {

    final RSAKey key;
    final RSAKey stranger;
    final HttpServer server;

    public FakeAuth() {
        try {
            key = new RSAKeyGenerator(2048).keyID("check-key").generate();
            stranger = new RSAKeyGenerator(2048).keyID("check-key").generate();
            server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        server.createContext("/oauth2/jwks", ex -> send(ex, new JWKSet(key.toPublicJWK()).toString()));
        server.createContext("/.well-known/openid-configuration", ex -> send(ex, metadata()));
        server.createContext("/.well-known/oauth-authorization-server", ex -> send(ex, metadata()));
        server.start();
    }

    String metadata() {
        return "{\"issuer\":\"" + issuer() + "\",\"jwks_uri\":\"" + issuer() + "/oauth2/jwks\",\"token_endpoint\":\"" + issuer() + "/oauth2/token\"}";
    }

    static void send(com.sun.net.httpserver.HttpExchange ex, String body) throws java.io.IOException {
        byte[] b = body.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().add("Content-Type", "application/json");
        ex.sendResponseHeaders(200, b.length);
        try (OutputStream out = ex.getResponseBody()) {
            out.write(b);
        }
    }

    public String issuer() {
        return "http://127.0.0.1:" + server.getAddress().getPort();
    }

    public String jwks() {
        return issuer() + "/oauth2/jwks";
    }

    /** A token for this audience with these scopes, valid for the given seconds (negative: already expired). */
    public String token(String audience, List<String> scopes, String subject, long seconds) {
        return sign(key, issuer(), audience, scopes, subject, seconds);
    }

    /** A token for Opsdesk's resource with extra claims (like "team"). */
    public String token(String audience, List<String> scopes, String subject, java.util.Map<String, Object> claims) {
        try {
            var now = System.currentTimeMillis();
            var b = new JWTClaimsSet.Builder().issuer(issuer()).subject(subject).audience(audience).jwtID(UUID.randomUUID().toString())
                    .issueTime(new Date(now - 60_000)).expirationTime(new Date(now + 300_000)).claim("scope", String.join(" ", scopes));
            claims.forEach(b::claim);
            var jwt = new SignedJWT(new JWSHeader.Builder(JWSAlgorithm.RS256).keyID(key.getKeyID()).build(), b.build());
            jwt.sign(new RSASSASigner(key));
            return jwt.serialize();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    /** A token signed with a key the sign-in service never published. */
    public String forged(String audience, List<String> scopes, String subject) {
        return sign(stranger, issuer(), audience, scopes, subject, 300);
    }

    static String sign(RSAKey k, String iss, String aud, List<String> scopes, String sub, long seconds) {
        try {
            var now = System.currentTimeMillis();
            var claims = new JWTClaimsSet.Builder().issuer(iss).subject(sub).jwtID(UUID.randomUUID().toString())
                    .issueTime(new Date(now - 60_000)).expirationTime(new Date(now + seconds * 1000))
                    .claim("scope", String.join(" ", scopes));
            if (aud != null) claims.audience(aud);
            var jwt = new SignedJWT(new JWSHeader.Builder(JWSAlgorithm.RS256).keyID(k.getKeyID()).build(), claims.build());
            jwt.sign(new RSASSASigner(k));
            return jwt.serialize();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    public void stop() {
        server.stop(0);
    }
}
