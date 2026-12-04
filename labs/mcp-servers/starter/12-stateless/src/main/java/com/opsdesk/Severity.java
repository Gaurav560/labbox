package com.opsdesk;

/** How bad an incident is: SEV1 (shops cannot take money) to SEV4 (a small annoyance). */
public enum Severity {
    SEV1, SEV2, SEV3, SEV4;

    /** True if an incident of this severity is at least as bad as the given one (SEV1 is worse than SEV2). */
    public boolean atLeast(Severity other) {
        return compareTo(other) <= 0;
    }
}
