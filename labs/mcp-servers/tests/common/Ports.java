package com.opsdesk.check;

import java.net.ServerSocket;

/** A free TCP port, for checks that must know Opsdesk's port before it starts (its allowed Host names include the port). */
public final class Ports {
    private Ports() {}

    public static int free() {
        try (var s = new ServerSocket(0)) {
            return s.getLocalPort();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }
}
