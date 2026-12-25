// The virtual camera: a Media Foundation source that the Windows camera service (Frame Server) loads.
// It holds no picture logic: every frame is asked from adbm-cam.exe through a named pipe.
// The set of interfaces and attributes follows Microsoft's documentation and the VCamSample project (MIT, Simon Mourier).
#include "common.h"
#include <mfapi.h>
#include <mfidl.h>
#include <mferror.h>
#include <ks.h>
#include <ksproxy.h>
#include <ksmedia.h>
#include <mfvirtualcamera.h>
#include <algorithm>
#include <deque>
#include <new>
#include <vector>

static volatile LONG g_objects;

#define TRY(x) do { HRESULT hr_ = (x); if (FAILED(hr_)) return hr_; } while (0)

struct Counted {
    volatile LONG refs = 1;
    Counted() { InterlockedIncrement(&g_objects); }
    virtual ~Counted() { InterlockedDecrement(&g_objects); }
};
#define REFCOUNT \
    STDMETHODIMP_(ULONG) AddRef() override { return InterlockedIncrement(&refs); } \
    STDMETHODIMP_(ULONG) Release() override { LONG n = InterlockedDecrement(&refs); if (!n) delete this; return n; }

// IMFAttributes by an inner store
template <class I> struct Attributes : I {
    Ptr<IMFAttributes> a;
    Attributes() { MFCreateAttributes(&a, 8); }
    STDMETHODIMP GetItem(REFGUID k, PROPVARIANT *v) override { return a->GetItem(k, v); }
    STDMETHODIMP GetItemType(REFGUID k, MF_ATTRIBUTE_TYPE *v) override { return a->GetItemType(k, v); }
    STDMETHODIMP CompareItem(REFGUID k, REFPROPVARIANT v, BOOL *r) override { return a->CompareItem(k, v, r); }
    STDMETHODIMP Compare(IMFAttributes *o, MF_ATTRIBUTES_MATCH_TYPE t, BOOL *r) override { return a->Compare(o, t, r); }
    STDMETHODIMP GetUINT32(REFGUID k, UINT32 *v) override { return a->GetUINT32(k, v); }
    STDMETHODIMP GetUINT64(REFGUID k, UINT64 *v) override { return a->GetUINT64(k, v); }
    STDMETHODIMP GetDouble(REFGUID k, double *v) override { return a->GetDouble(k, v); }
    STDMETHODIMP GetGUID(REFGUID k, GUID *v) override { return a->GetGUID(k, v); }
    STDMETHODIMP GetStringLength(REFGUID k, UINT32 *n) override { return a->GetStringLength(k, n); }
    STDMETHODIMP GetString(REFGUID k, LPWSTR v, UINT32 n, UINT32 *l) override { return a->GetString(k, v, n, l); }
    STDMETHODIMP GetAllocatedString(REFGUID k, LPWSTR *v, UINT32 *n) override { return a->GetAllocatedString(k, v, n); }
    STDMETHODIMP GetBlobSize(REFGUID k, UINT32 *n) override { return a->GetBlobSize(k, n); }
    STDMETHODIMP GetBlob(REFGUID k, UINT8 *v, UINT32 n, UINT32 *l) override { return a->GetBlob(k, v, n, l); }
    STDMETHODIMP GetAllocatedBlob(REFGUID k, UINT8 **v, UINT32 *n) override { return a->GetAllocatedBlob(k, v, n); }
    STDMETHODIMP GetUnknown(REFGUID k, REFIID i, LPVOID *v) override { return a->GetUnknown(k, i, v); }
    STDMETHODIMP SetItem(REFGUID k, REFPROPVARIANT v) override { return a->SetItem(k, v); }
    STDMETHODIMP DeleteItem(REFGUID k) override { return a->DeleteItem(k); }
    STDMETHODIMP DeleteAllItems() override { return a->DeleteAllItems(); }
    STDMETHODIMP SetUINT32(REFGUID k, UINT32 v) override { return a->SetUINT32(k, v); }
    STDMETHODIMP SetUINT64(REFGUID k, UINT64 v) override { return a->SetUINT64(k, v); }
    STDMETHODIMP SetDouble(REFGUID k, double v) override { return a->SetDouble(k, v); }
    STDMETHODIMP SetGUID(REFGUID k, REFGUID v) override { return a->SetGUID(k, v); }
    STDMETHODIMP SetString(REFGUID k, LPCWSTR v) override { return a->SetString(k, v); }
    STDMETHODIMP SetBlob(REFGUID k, const UINT8 *v, UINT32 n) override { return a->SetBlob(k, v, n); }
    STDMETHODIMP SetUnknown(REFGUID k, IUnknown *v) override { return a->SetUnknown(k, v); }
    STDMETHODIMP LockStore() override { return a->LockStore(); }
    STDMETHODIMP UnlockStore() override { return a->UnlockStore(); }
    STDMETHODIMP GetCount(UINT32 *n) override { return a->GetCount(n); }
    STDMETHODIMP GetItemByIndex(UINT32 i, GUID *k, PROPVARIANT *v) override { return a->GetItemByIndex(i, k, v); }
    STDMETHODIMP CopyAllItems(IMFAttributes *o) override { return a->CopyAllItems(o); }
};

struct Events {
    SRWLOCK lock = SRWLOCK_INIT;
    Ptr<IMFMediaEventQueue> q;  // none after close()
    Events() { MFCreateEventQueue(&q); }
    Ptr<IMFMediaEventQueue> get() { Lock g(lock); return q; }
    HRESULT send(MediaEventType t, IUnknown *u) {
        auto x = get();
        return x ? x->QueueEventParamUnk(t, GUID_NULL, S_OK, u) : MF_E_SHUTDOWN;
    }
    HRESULT send(MediaEventType t) {
        PROPVARIANT v;
        PropVariantInit(&v);
        v.vt = VT_I8;
        v.hVal.QuadPart = MFGetSystemTime();
        auto x = get();
        return x ? x->QueueEventParamVar(t, GUID_NULL, S_OK, &v) : MF_E_SHUTDOWN;
    }
    void close() {
        auto x = get();
        if (x) x->Shutdown();
        Lock g(lock);
        drop(q.p);
    }
};
#define EVENTS \
    Events ev; \
    STDMETHODIMP BeginGetEvent(IMFAsyncCallback *c, IUnknown *s) override { auto q = ev.get(); return q ? q->BeginGetEvent(c, s) : MF_E_SHUTDOWN; } \
    STDMETHODIMP EndGetEvent(IMFAsyncResult *r, IMFMediaEvent **e) override { auto q = ev.get(); return q ? q->EndGetEvent(r, e) : MF_E_SHUTDOWN; } \
    STDMETHODIMP GetEvent(DWORD f, IMFMediaEvent **e) override { auto q = ev.get(); return q ? q->GetEvent(f, e) : MF_E_SHUTDOWN; } \
    STDMETHODIMP QueueEvent(MediaEventType t, REFGUID g, HRESULT h, const PROPVARIANT *v) override { \
        auto q = ev.get(); return q ? q->QueueEventParamVar(t, g, h, v) : MF_E_SHUTDOWN; }
#define KS_NOTHING \
    STDMETHODIMP_(NTSTATUS) KsProperty(PKSPROPERTY, ULONG, LPVOID, ULONG, ULONG *) override { return HRESULT_FROM_WIN32(ERROR_SET_NOT_FOUND); } \
    STDMETHODIMP_(NTSTATUS) KsMethod(PKSMETHOD, ULONG, LPVOID, ULONG, ULONG *) override { return HRESULT_FROM_WIN32(ERROR_SET_NOT_FOUND); } \
    STDMETHODIMP_(NTSTATUS) KsEvent(PKSEVENT, ULONG, LPVOID, ULONG, ULONG *) override { return HRESULT_FROM_WIN32(ERROR_SET_NOT_FOUND); }

// One picture at a time from adbm-cam.exe. No answer in time: the connection is dropped and tried again at the next frame.
struct Feed {
    HANDLE pipe = INVALID_HANDLE_VALUE, event = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    ~Feed() { close(); CloseHandle(event); }
    void close() {
        if (pipe != INVALID_HANDLE_VALUE) CloseHandle(pipe);
        pipe = INVALID_HANDLE_VALUE;
    }
    bool io(bool write, void *data, DWORD size) {
        for (BYTE *p = (BYTE *)data; size;) {
            OVERLAPPED o = {};
            o.hEvent = event;
            DWORD n = 0;
            BOOL ok = write ? WriteFile(pipe, p, size, nullptr, &o) : ReadFile(pipe, p, size, nullptr, &o);
            if (!ok && GetLastError() != ERROR_IO_PENDING) return false;
            if (WaitForSingleObject(event, 500) != WAIT_OBJECT_0) CancelIoEx(pipe, &o);
            if (!GetOverlappedResult(pipe, &o, &n, TRUE) || !n) return false;
            p += n;
            size -= n;
        }
        return true;
    }
    bool frame(UINT32 w, UINT32 h, std::vector<BYTE> &out) {
        if (pipe == INVALID_HANDLE_VALUE)
            pipe = CreateFileW(CAM_PIPE, GENERIC_READ | GENERIC_WRITE, 0, nullptr, OPEN_EXISTING,
                               FILE_FLAG_OVERLAPPED | SECURITY_SQOS_PRESENT | SECURITY_ANONYMOUS, nullptr);
        if (pipe == INVALID_HANDLE_VALUE) return false;
        FrameRequest r = {w, h};
        if (io(true, &r, sizeof r) && io(false, out.data(), (DWORD)out.size())) return true;
        close();
        return false;
    }
};

static void put_picture(const BYTE *nv12, UINT32 w, UINT32 h, bool yuy2, BYTE *dst, LONG pitch) {
    const BYTE *uv = nv12 + (size_t)w * h;
    if (!yuy2) {
        for (UINT32 y = 0; y < h; y++) memcpy(dst + (ptrdiff_t)pitch * y, nv12 + (size_t)w * y, w);
        for (UINT32 y = 0; y < h / 2; y++) memcpy(dst + (ptrdiff_t)pitch * (h + y), uv + (size_t)w * y, w);
        return;
    }
    for (UINT32 y = 0; y < h; y++) {
        BYTE *d = dst + (ptrdiff_t)pitch * y;
        const BYTE *s = nv12 + (size_t)w * y, *c = uv + (size_t)w * (y / 2);
        for (UINT32 x = 0; x < w; x += 2, d += 4) {
            d[0] = s[x];
            d[1] = c[x];
            d[2] = s[x + 1];
            d[3] = c[x + 1];
        }
    }
}

static HRESULT video_type(const GUID &sub, UINT32 w, UINT32 h, IMFMediaType **out) {
    bool yuy2 = sub == MFVideoFormat_YUY2;
    UINT32 size = yuy2 ? w * h * 2 : w * h * 3 / 2;
    TRY(MFCreateMediaType(out));
    IMFMediaType *t = *out;
    t->SetGUID(MF_MT_MAJOR_TYPE, MFMediaType_Video);
    t->SetGUID(MF_MT_SUBTYPE, sub);
    t->SetUINT32(MF_MT_INTERLACE_MODE, MFVideoInterlace_Progressive);
    t->SetUINT32(MF_MT_ALL_SAMPLES_INDEPENDENT, TRUE);
    t->SetUINT32(MF_MT_FIXED_SIZE_SAMPLES, TRUE);
    t->SetUINT32(MF_MT_SAMPLE_SIZE, size);
    t->SetUINT32(MF_MT_DEFAULT_STRIDE, yuy2 ? w * 2 : w);
    t->SetUINT32(MF_MT_AVG_BITRATE, size * 8 * 30);
    t->SetUINT32(MF_MT_VIDEO_NOMINAL_RANGE, MFNominalRange_16_235);
    MFSetAttributeSize(t, MF_MT_FRAME_SIZE, w, h);
    MFSetAttributeRatio(t, MF_MT_FRAME_RATE, 30, 1);
    MFSetAttributeRatio(t, MF_MT_PIXEL_ASPECT_RATIO, 1, 1);
    return S_OK;
}

struct Stream : Counted, IMFMediaStream2, Attributes<IMFAttributes>, IKsControl {
    SRWLOCK lock = SRWLOCK_INIT;
    IMFMediaSource *source;  // not counted: the source owns the stream; cleared by shutdown()
    Ptr<IMFStreamDescriptor> desc;
    Ptr<IMFVideoSampleAllocator> alloc;
    Ptr<IMFMediaType> current;
    std::deque<Ptr<IUnknown>> wanted;  // tokens of asked samples, null for "no token"
    HANDLE wake = CreateEventW(nullptr, FALSE, FALSE, nullptr), thread = nullptr;
    volatile bool quit = false;
    MF_STREAM_STATE state = MF_STREAM_STATE_STOPPED;
    UINT32 w = 0, h = 0;
    bool yuy2 = false;
    EVENTS
    KS_NOTHING
    REFCOUNT

    explicit Stream(IMFMediaSource *s) : source(s) {}
    ~Stream() { stop_thread(); CloseHandle(wake); }

    HRESULT init() {
        SetGUID(MF_DEVICESTREAM_STREAM_CATEGORY, PINNAME_VIDEO_CAPTURE);
        SetUINT32(MF_DEVICESTREAM_STREAM_ID, 0);
        SetUINT32(MF_DEVICESTREAM_FRAMESERVER_SHARED, 1);
        SetUINT32(MF_DEVICESTREAM_ATTRIBUTE_FRAMESOURCE_TYPES, MFFrameSourceTypes_Color);
        Ptr<IMFMediaType> t[4];
        TRY(video_type(MFVideoFormat_NV12, 1280, 720, &t[0]));
        TRY(video_type(MFVideoFormat_NV12, 1920, 1080, &t[1]));
        TRY(video_type(MFVideoFormat_YUY2, 1280, 720, &t[2]));  // older DirectShow programs know only YUY2
        TRY(video_type(MFVideoFormat_YUY2, 1920, 1080, &t[3]));
        IMFMediaType *raw[] = {t[0], t[1], t[2], t[3]};
        TRY(MFCreateStreamDescriptor(0, ARRAYSIZE(raw), raw, &desc));
        Ptr<IMFMediaTypeHandler> th;
        TRY(desc->GetMediaTypeHandler(&th));
        return th->SetCurrentMediaType(raw[0]);
    }

    STDMETHODIMP QueryInterface(REFIID i, void **v) override {
        if (!v) return E_POINTER;
        *v = nullptr;
        if (i == __uuidof(IUnknown) || i == __uuidof(IMFMediaEventGenerator) || i == __uuidof(IMFMediaStream) || i == __uuidof(IMFMediaStream2))
            *v = static_cast<IMFMediaStream2 *>(this);
        else if (i == __uuidof(IMFAttributes)) *v = static_cast<IMFAttributes *>(this);
        else if (i == __uuidof(IKsControl)) *v = static_cast<IKsControl *>(this);
        else return E_NOINTERFACE;
        AddRef();
        return S_OK;
    }

    HRESULT start(IMFMediaType *asked) {
        stop_thread();
        if (asked) {
            drop(current.p);
            asked->AddRef();
            current.p = asked;
        }
        IMFMediaType *type = current;
        if (type) {
            GUID sub = {};
            TRY(type->GetGUID(MF_MT_SUBTYPE, &sub));
            TRY(MFGetAttributeSize(type, MF_MT_FRAME_SIZE, &w, &h));
            yuy2 = sub == MFVideoFormat_YUY2;
            if (!alloc) TRY(MFCreateVideoSampleAllocatorEx(IID_PPV_ARGS(&alloc)));
            alloc->UninitializeSampleAllocator();
            TRY(alloc->InitializeSampleAllocator(10, type));
        }
        if (!w || !alloc) return MF_E_INVALIDMEDIATYPE;
        quit = false;
        thread = CreateThread(nullptr, 0, [](void *p) -> DWORD { ((Stream *)p)->work(); return 0; }, this, 0, nullptr);
        if (!thread) return E_OUTOFMEMORY;
        state = MF_STREAM_STATE_RUNNING;
        return ev.send(MEStreamStarted);
    }

    HRESULT stop() {
        stop_thread();
        if (alloc) alloc->UninitializeSampleAllocator();
        state = MF_STREAM_STATE_STOPPED;
        return ev.send(MEStreamStopped);
    }

    void stop_thread() {
        if (!thread) return;
        quit = true;
        SetEvent(wake);
        WaitForSingleObject(thread, INFINITE);
        CloseHandle(thread);
        thread = nullptr;
        Lock g(lock);
        wanted.clear();
    }

    void shutdown() {
        stop_thread();
        ev.close();
        Lock g(lock);
        source = nullptr;
    }

    // 30 pictures a second, each only when somebody asked for it
    void work() {
        CoInitializeEx(nullptr, COINIT_MULTITHREADED);
        Feed feed;
        std::vector<BYTE> pic((size_t)w * h * 3 / 2);
        memset(pic.data(), 16, (size_t)w * h);
        memset(pic.data() + (size_t)w * h, 128, (size_t)w * h / 2);  // black until the first answer
        LONGLONG next = MFGetSystemTime();
        while (!quit) {
            {
                Lock g(lock);
                if (wanted.empty()) goto idle;
            }
            {
                LONGLONG now = MFGetSystemTime();
                if (next > now) Sleep((DWORD)((next - now) / 10000));
                next = std::max(next + 333333, now);
            }
            if (quit) break;
            feed.frame(w, h, pic);
            if (!deliver(pic)) Sleep(5);  // every buffer is still in use
            continue;
        idle:
            WaitForSingleObject(wake, 100);
        }
        CoUninitialize();
    }

    bool deliver(const std::vector<BYTE> &pic) {
        Ptr<IMFSample> s;
        Ptr<IMFMediaBuffer> b;
        Ptr<IMF2DBuffer2> b2;
        if (FAILED(alloc->AllocateSample(&s)) || FAILED(s->GetBufferByIndex(0, &b))) return false;
        BYTE *line = nullptr, *start = nullptr;
        LONG pitch = 0;
        DWORD len = 0;
        if (SUCCEEDED(b->QueryInterface(IID_PPV_ARGS(&b2)))) {
            if (FAILED(b2->Lock2DSize(MF2DBuffer_LockFlags_Write, &line, &pitch, &start, &len))) return false;
            put_picture(pic.data(), w, h, yuy2, line, pitch);
            b2->Unlock2D();
            if (SUCCEEDED(b2->GetContiguousLength(&len))) b->SetCurrentLength(len);
        } else {
            if (FAILED(b->Lock(&line, &len, nullptr))) return false;
            put_picture(pic.data(), w, h, yuy2, line, yuy2 ? w * 2 : w);
            b->Unlock();
            b->SetCurrentLength(yuy2 ? w * h * 2 : w * h * 3 / 2);
        }
        s->SetSampleTime(MFGetSystemTime());
        s->SetSampleDuration(333333);
        Ptr<IUnknown> token;
        {
            Lock g(lock);
            if (wanted.empty()) return true;
            token = wanted.front();
            wanted.pop_front();
        }
        if (token) s->SetUnknown(MFSampleExtension_Token, token);
        ev.send(MEMediaSample, s);
        return true;
    }

    STDMETHODIMP GetMediaSource(IMFMediaSource **v) override {
        if (!v) return E_POINTER;
        Lock g(lock);
        *v = source;
        if (!source) return MF_E_SHUTDOWN;
        source->AddRef();
        return S_OK;
    }
    STDMETHODIMP GetStreamDescriptor(IMFStreamDescriptor **v) override {
        if (!v) return E_POINTER;
        *v = desc;
        desc->AddRef();
        return S_OK;
    }
    STDMETHODIMP RequestSample(IUnknown *token) override {
        Lock g(lock);
        if (!source) return MF_E_SHUTDOWN;
        if (state != MF_STREAM_STATE_RUNNING) return MF_E_INVALIDREQUEST;
        Ptr<IUnknown> t;
        t.p = token;
        if (token) token->AddRef();
        wanted.push_back(t);
        SetEvent(wake);
        return S_OK;
    }
    STDMETHODIMP SetStreamState(MF_STREAM_STATE v) override {
        if (v == state) return S_OK;
        if (v == MF_STREAM_STATE_RUNNING) return start(nullptr);
        if (v == MF_STREAM_STATE_STOPPED) return stop();
        return MF_E_INVALID_STATE_TRANSITION;
    }
    STDMETHODIMP GetStreamState(MF_STREAM_STATE *v) override {
        if (!v) return E_POINTER;
        *v = state;
        return S_OK;
    }
};

struct Source : Counted, IMFMediaSource2, IMFGetService, IMFSampleAllocatorControl, IKsControl {
    SRWLOCK lock = SRWLOCK_INIT;
    Ptr<IMFAttributes> attrs;
    Ptr<IMFPresentationDescriptor> pd;
    Stream *stream = nullptr;
    bool dead = false;
    EVENTS
    KS_NOTHING
    REFCOUNT

    ~Source() {
        if (stream) stream->shutdown();
        drop(stream);
    }

    HRESULT init(IMFAttributes *from) {
        TRY(MFCreateAttributes(&attrs, 4));
        if (from) from->CopyAllItems(attrs);
        Ptr<IMFSensorProfileCollection> all;
        Ptr<IMFSensorProfile> p;
        TRY(MFCreateSensorProfileCollection(&all));
        TRY(MFCreateSensorProfile(KSCAMERAPROFILE_Legacy, 0, nullptr, &p));
        TRY(p->AddProfileFilter(0, L"((RES==;FRT<=30,1;SUT==))"));
        TRY(all->AddProfile(p));
        TRY(attrs->SetUnknown(MF_DEVICEMFT_SENSORPROFILE_COLLECTION, all));
        stream = new (std::nothrow) Stream(this);
        if (!stream) return E_OUTOFMEMORY;
        TRY(stream->init());
        IMFStreamDescriptor *d = stream->desc;
        TRY(MFCreatePresentationDescriptor(1, &d, &pd));
        return S_OK;
    }

    STDMETHODIMP QueryInterface(REFIID i, void **v) override {
        if (!v) return E_POINTER;
        *v = nullptr;
        if (i == __uuidof(IUnknown) || i == __uuidof(IMFMediaEventGenerator) || i == __uuidof(IMFMediaSource) || i == __uuidof(IMFMediaSourceEx) ||
            i == __uuidof(IMFMediaSource2))
            *v = static_cast<IMFMediaSource2 *>(this);
        else if (i == __uuidof(IMFGetService)) *v = static_cast<IMFGetService *>(this);
        else if (i == __uuidof(IMFSampleAllocatorControl)) *v = static_cast<IMFSampleAllocatorControl *>(this);
        else if (i == __uuidof(IKsControl)) *v = static_cast<IKsControl *>(this);
        else return E_NOINTERFACE;
        AddRef();
        return S_OK;
    }

    STDMETHODIMP GetCharacteristics(DWORD *v) override {
        if (!v) return E_POINTER;
        *v = MFMEDIASOURCE_IS_LIVE;
        return dead ? MF_E_SHUTDOWN : S_OK;
    }
    STDMETHODIMP CreatePresentationDescriptor(IMFPresentationDescriptor **v) override {
        if (!v) return E_POINTER;
        Lock g(lock);
        return dead ? MF_E_SHUTDOWN : pd->Clone(v);
    }
    STDMETHODIMP Start(IMFPresentationDescriptor *want, const GUID *format, const PROPVARIANT *pos) override {
        if (!want || !pos) return E_POINTER;
        if (format && *format != GUID_NULL) return MF_E_UNSUPPORTED_TIME_FORMAT;
        Lock g(lock);
        if (dead) return MF_E_SHUTDOWN;
        BOOL on = FALSE;
        Ptr<IMFStreamDescriptor> d;
        TRY(want->GetStreamDescriptorByIndex(0, &on, &d));
        bool was = stream->state != MF_STREAM_STATE_STOPPED;
        if (on) {
            Ptr<IMFMediaTypeHandler> th;
            Ptr<IMFMediaType> type;
            TRY(d->GetMediaTypeHandler(&th));
            TRY(th->GetCurrentMediaType(&type));
            pd->SelectStream(0);
            TRY(ev.send(was ? MEUpdatedStream : MENewStream, static_cast<IMFMediaStream2 *>(stream)));
            TRY(stream->start(type));
        } else if (was) {
            pd->DeselectStream(0);
            TRY(stream->stop());
        }
        return ev.send(MESourceStarted);
    }
    STDMETHODIMP Stop() override {
        Lock g(lock);
        if (dead) return MF_E_SHUTDOWN;
        stream->stop();
        pd->DeselectStream(0);
        return ev.send(MESourceStopped);
    }
    STDMETHODIMP Pause() override { return MF_E_INVALID_STATE_TRANSITION; }
    STDMETHODIMP Shutdown() override {
        Lock g(lock);
        if (dead) return MF_E_SHUTDOWN;
        dead = true;
        stream->shutdown();
        ev.close();
        return S_OK;
    }
    STDMETHODIMP GetSourceAttributes(IMFAttributes **v) override {
        if (!v) return E_POINTER;
        *v = attrs;
        attrs->AddRef();
        return S_OK;
    }
    STDMETHODIMP GetStreamAttributes(DWORD id, IMFAttributes **v) override {
        if (!v) return E_POINTER;
        *v = nullptr;
        return id ? MF_E_INVALIDSTREAMNUMBER : stream->QueryInterface(IID_PPV_ARGS(v));
    }
    STDMETHODIMP SetD3DManager(IUnknown *) override { return S_OK; }  // pictures stay in ordinary memory
    STDMETHODIMP SetMediaType(DWORD id, IMFMediaType *t) override { return !t ? E_POINTER : id ? MF_E_INVALIDSTREAMNUMBER : S_OK; }
    STDMETHODIMP GetService(REFGUID, REFIID, LPVOID *v) override {
        if (v) *v = nullptr;
        return MF_E_UNSUPPORTED_SERVICE;
    }
    STDMETHODIMP SetDefaultAllocator(DWORD id, IUnknown *x) override {
        if (!x) return E_POINTER;
        if (id) return MF_E_INVALIDSTREAMNUMBER;
        Lock g(lock);
        return x->QueryInterface(IID_PPV_ARGS(&stream->alloc));
    }
    STDMETHODIMP GetAllocatorUsage(DWORD id, DWORD *in, MFSampleAllocatorUsage *use) override {
        if (!in || !use) return E_POINTER;
        if (id) return MF_E_INVALIDSTREAMNUMBER;
        *in = id;
        *use = MFSampleAllocatorUsage_UsesProvidedAllocator;
        return S_OK;
    }
};

struct Activator : Counted, Attributes<IMFActivate> {
    Source *source = nullptr;
    REFCOUNT
    ~Activator() { drop(source); }
    HRESULT init() {
        SetUINT32(MF_VIRTUALCAMERA_PROVIDE_ASSOCIATED_CAMERA_SOURCES, 1);
        SetGUID(MFT_TRANSFORM_CLSID_Attribute, CAM_CLSID);
        return S_OK;
    }
    STDMETHODIMP QueryInterface(REFIID i, void **v) override {
        if (!v) return E_POINTER;
        *v = nullptr;
        if (i != __uuidof(IUnknown) && i != __uuidof(IMFAttributes) && i != __uuidof(IMFActivate)) return E_NOINTERFACE;
        *v = static_cast<IMFActivate *>(this);
        AddRef();
        return S_OK;
    }
    STDMETHODIMP ActivateObject(REFIID i, void **v) override {
        if (!v) return E_POINTER;
        *v = nullptr;
        if (!source) {
            Source *s = new (std::nothrow) Source;
            if (!s) return E_OUTOFMEMORY;
            HRESULT hr = s->init(a);
            if (FAILED(hr)) {
                drop(s);
                return hr;
            }
            source = s;
        }
        return source->QueryInterface(i, v);
    }
    STDMETHODIMP ShutdownObject() override { return S_OK; }
    STDMETHODIMP DetachObject() override {
        drop(source);
        return S_OK;
    }
};

struct Factory : Counted, IClassFactory {
    REFCOUNT
    STDMETHODIMP QueryInterface(REFIID i, void **v) override {
        if (!v) return E_POINTER;
        *v = nullptr;
        if (i != __uuidof(IUnknown) && i != __uuidof(IClassFactory)) return E_NOINTERFACE;
        *v = static_cast<IClassFactory *>(this);
        AddRef();
        return S_OK;
    }
    STDMETHODIMP CreateInstance(IUnknown *outer, REFIID i, void **v) override {
        if (!v) return E_POINTER;
        *v = nullptr;
        if (outer) return CLASS_E_NOAGGREGATION;
        Activator *x = new (std::nothrow) Activator;
        if (!x) return E_OUTOFMEMORY;
        HRESULT hr = x->init();
        if (SUCCEEDED(hr)) hr = x->QueryInterface(i, v);
        x->Release();
        return hr;
    }
    STDMETHODIMP LockServer(BOOL on) override {
        on ? InterlockedIncrement(&g_objects) : InterlockedDecrement(&g_objects);
        return S_OK;
    }
};

STDAPI DllGetClassObject(REFCLSID c, REFIID i, void **v) {
    if (!v) return E_POINTER;
    *v = nullptr;
    if (c != CAM_CLSID) return CLASS_E_CLASSNOTAVAILABLE;
    Factory *f = new (std::nothrow) Factory;
    if (!f) return E_OUTOFMEMORY;
    HRESULT hr = f->QueryInterface(i, v);
    f->Release();
    return hr;
}

STDAPI DllCanUnloadNow() { return g_objects ? S_FALSE : S_OK; }
