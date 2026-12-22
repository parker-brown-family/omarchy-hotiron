// Test rig only: writes to the window's log each time Qt adds a font to the list all threads share, and whether the page
// engine, whose threads read that list, was running by then.
#define _GNU_SOURCE
#include <dirent.h>
#include <dlfcn.h>
#include <stdio.h>
#include <string.h>
static int engine(void) {
    DIR* d = opendir("/proc/self/task");
    int found = 0;
    for (struct dirent* e; d && (e = readdir(d));) {
        char path[300], name[32] = "";
        snprintf(path, sizeof path, "/proc/self/task/%s/comm", e->d_name);
        FILE* f = fopen(path, "r");
        if (f) { if (fgets(name, sizeof name, f) && (!strncmp(name, "ThreadPool", 10) || !strncmp(name, "Chrome_", 7))) found = 1; fclose(f); }
    }
    if (d) closedir(d);
    return found;
}
int _ZN13QFontDatabase18addApplicationFontERK7QString(const void* name) {
    static int (*real)(const void*);
    if (!real) real = dlsym(RTLD_NEXT, "_ZN13QFontDatabase18addApplicationFontERK7QString");
    fprintf(stderr, "FONT ADDED %s\n", engine() ? "beside the engine" : "before the engine");
    return real(name);
}
