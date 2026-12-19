// Test rig only: every name a process of the window looks up, written to its log as "LOOKUP <name>".
#define _GNU_SOURCE
#include <dlfcn.h>
#include <netdb.h>
#include <stdio.h>
int getaddrinfo(const char* n, const char* s, const struct addrinfo* h, struct addrinfo** r) {
    static int (*real)(const char*, const char*, const struct addrinfo*, struct addrinfo**);
    if (!real) real = dlsym(RTLD_NEXT, "getaddrinfo");
    fprintf(stderr, "LOOKUP %s\n", n ? n : "");
    return real(n, s, h, r);
}
__attribute__((constructor)) static void armed(void) { fprintf(stderr, "LOOKUPS WATCHED\n"); }
