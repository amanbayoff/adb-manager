// Shared by vcam.dll (loaded by the Windows camera service) and adbm-cam.exe (started by ADB Manager).
#pragma once
#include <windows.h>
#include <string>

#define CAM_VERSION 1  // raise when vcam.dll changes: the program then offers to install it again
#define CAM_CLSID_TEXT L"{B18E171F-0824-47C4-9EB4-D07B72857D67}"
static const GUID CAM_CLSID = {0xb18e171f, 0x0824, 0x47c4, {0x9e, 0xb4, 0xd0, 0x7b, 0x72, 0x85, 0x7d, 0x67}};
#define CAM_PIPE L"\\\\.\\pipe\\adbm-camera"

// The camera asks for each picture and says the size it needs; the answer is one NV12 picture: width * height * 3 / 2 bytes.
struct FrameRequest {
    UINT32 width, height;
};

template <class T> void drop(T *&p) {
    if (p) p->Release();
    p = nullptr;
}

template <class T> struct Ptr {  // smallest COM pointer
    T *p = nullptr;
    Ptr() {}
    Ptr(const Ptr &o) : p(o.p) { if (p) p->AddRef(); }
    Ptr &operator=(const Ptr &o) {
        if (o.p) o.p->AddRef();
        drop(p);
        p = o.p;
        return *this;
    }
    ~Ptr() { drop(p); }
    T **operator&() { drop(p); return &p; }
    T *operator->() const { return p; }
    operator T *() const { return p; }
};

struct Lock {
    SRWLOCK &l;
    explicit Lock(SRWLOCK &x) : l(x) { AcquireSRWLockExclusive(&l); }
    ~Lock() { ReleaseSRWLockExclusive(&l); }
};
