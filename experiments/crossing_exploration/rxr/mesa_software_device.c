/* Limit this Habitat process's EGL device list to Mesa's software device.
 * Habitat-Sim 0.2.4 with CUDA device -1 otherwise picks the first EGL device.
 * Use EGL's device extensions so the selection does not depend on device order.
 */
#include <dlfcn.h>
#include <string.h>

typedef void (*Proc)(void);
typedef Proc (*GetProc)(const char *);
typedef unsigned int (*QueryDevices)(int, void **, int *);
typedef const char *(*DeviceString)(void *, int);

static GetProc system_egl(void) {
    static void *lib;
    if (!lib) lib = dlopen("libEGL.so.1", RTLD_NOW | RTLD_LOCAL);
    return lib ? (GetProc)dlsym(lib, "eglGetProcAddress") : NULL;
}

unsigned int eglQueryDevicesEXT(int capacity, void **out, int *count) {
    GetProc get = system_egl();
    if (!count || !get) return 0;
    QueryDevices query = (QueryDevices)get("eglQueryDevicesEXT");
    DeviceString describe = (DeviceString)get("eglQueryDeviceStringEXT");
    void *devices[64];
    int n = 0;
    if (!query || !describe || !query(64, devices, &n)) return 0;
    *count = 0;
    for (int i = 0; i < n; ++i) {
        const char *extensions = describe(devices[i], 0x3055 /* EGL_EXTENSIONS */);
        if (extensions && strstr(extensions, "EGL_MESA_device_software")) {
            if (!out || capacity > 0) {
                if (out) out[0] = devices[i];
                *count = 1;
            }
            break;
        }
    }
    return 1;
}

Proc eglGetProcAddress(const char *name) {
    if (strcmp(name, "eglQueryDevicesEXT") == 0) return (Proc)eglQueryDevicesEXT;
    GetProc get = system_egl();
    return get ? get(name) : NULL;
}
