// adbm-cam.exe: started by ADB Manager without a window.
//   run                      the camera exists while this runs; commands come by stdin, news go to stdout (see README.md)
//   state                    what is installed, as key=value lines
//   setup [--camera DLL] [--mic DIR]   install (asks for administrator rights itself)
//   remove [--camera] [--mic]          remove the same way
//   probe N FILE WIDTH, listen MS FILE, devices   tests only: read the camera or the microphone as another program would
#include "common.h"
#include <mfapi.h>
#include <mfidl.h>
#include <mferror.h>
#include <mfreadwrite.h>
#include <mftransform.h>
#include <mfvirtualcamera.h>
#include <wmcodecdsp.h>
#include <codecapi.h>
#include <strmif.h>
#include <mmdeviceapi.h>
#include <audioclient.h>
#include <functiondiscoverykeys_devpkey.h>
#include <setupapi.h>
#include <sddl.h>
#include <shellapi.h>
#include <shlobj.h>
#include <mmsystem.h>
#include <avrt.h>
#include <algorithm>
#include <cstdio>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

typedef std::vector<BYTE> Bytes;
typedef std::wstring W;

static std::string utf8(const W &s) {
    int n = WideCharToMultiByte(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0, nullptr, nullptr);
    std::string r(n, 0);
    WideCharToMultiByte(CP_UTF8, 0, s.data(), (int)s.size(), &r[0], n, nullptr, nullptr);
    return r;
}
static W wide(const std::string &s) {
    int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0);
    W r(n, 0);
    MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), &r[0], n);
    return r;
}
static std::string hex(long x) {
    char b[16];
    snprintf(b, sizeof b, "0x%08lX", x);
    return b;
}

// --- packets: the same 16 byte head for stdin, stdout and the phone's stream (numbers are big-endian) ---
enum { P_VIDEO_START = 1, P_VIDEO = 2, P_AUDIO = 3, P_STATUS = 4, P_PING = 5, P_SETUP = 10, P_IDLE = 11, P_NEWS = 20, P_PREVIEW = 21 };
#pragma pack(push, 1)
struct Head {
    BYTE type, flags;
    UINT16 turn;  // degrees clockwise to make the picture upright; preview: width
    UINT32 size;
    UINT64 pts;  // microseconds; preview: height
};
#pragma pack(pop)
static_assert(sizeof(Head) == 16, "head");

static std::mutex g_out;
static HANDLE g_stdout, g_stdin;
static bool write_all(HANDLE h, const void *data, size_t n) {
    for (const BYTE *p = (const BYTE *)data; n;) {
        DWORD k = 0;
        if (!WriteFile(h, p, (DWORD)std::min<size_t>(n, 1 << 20), &k, nullptr) || !k) return false;
        p += k;
        n -= k;
    }
    return true;
}
static void send(BYTE type, const void *data, size_t n, UINT16 a = 0, UINT64 b = 0) {
    Head h = {type, 0, _byteswap_ushort(a), _byteswap_ulong((UINT32)n), _byteswap_uint64(b)};
    std::lock_guard<std::mutex> g(g_out);
    if (!write_all(g_stdout, &h, sizeof h) || !write_all(g_stdout, data, n)) ExitProcess(0);  // the program is gone
}
static void news(const std::string &s) { send(P_NEWS, s.data(), s.size()); }

// --- pictures ---
struct Picture {
    int w = 0, h = 0, turn = 0;
    Bytes px;  // NV12 without gaps
};
typedef std::shared_ptr<const Picture> Pic;

static std::mutex g_pic_lock;
static Pic g_pic, g_idle;
static ULONGLONG g_pic_time;
static bool g_mirror, g_preview;
static UINT64 g_pic_no;

/** src upright, whole and centred in w x h; the rest is black. Bilinear. */
static void compose(const Picture &s, bool mirror, int w, int h, Bytes &out) {
    out.resize((size_t)w * h * 3 / 2);
    int turn = ((s.turn % 360) + 360) % 360;
    if (!turn && !mirror && s.w == w && s.h == h) {
        out = s.px;
        return;
    }
    memset(out.data(), 16, (size_t)w * h);
    memset(out.data() + (size_t)w * h, 128, (size_t)w * h / 2);
    bool side = turn == 90 || turn == 270;
    int uw = side ? s.h : s.w, uh = side ? s.w : s.h;
    int dw = w, dh = (int)((INT64)w * uh / uw);
    if (dh > h) {
        dh = h;
        dw = (int)((INT64)h * uw / uh);
    }
    dw &= ~1;
    dh &= ~1;
    if (dw < 2 || dh < 2) return;
    int ox = (w - dw) / 2 & ~1, oy = (h - dh) / 2 & ~1;
    // plane by plane: step is the distance of two samples in bytes, n the channels
    auto plane = [&](const BYTE *src, int sw, int sh, int pitch, int n, BYTE *dst, int dpitch, int pw, int ph) {
        int rw = side ? sh : sw, rh = side ? sw : sh;
        struct At { int i, f; };
        auto line = [](int count, int len, bool back) {  // position of each output sample on a source axis, 8 bit fraction
            std::vector<At> r(count);
            for (int k = 0; k < count; k++) {
                INT64 v = ((INT64)(2 * k + 1) * len * 256 / count - 256) / 2;
                v = std::max<INT64>(0, std::min<INT64>(v, (INT64)(len - 1) * 256));
                if (back) v = (INT64)(len - 1) * 256 - v;
                int i = (int)(v >> 8), f = (int)(v & 255);
                if (i >= len - 1) i = std::max(0, len - 2), f = len > 1 ? 256 : 0;
                r[k] = {i, f};
            }
            return r;
        };
        // upright (x, y): 0: sx=x sy=y; 90: sx=y sy=H-1-x; 180: both back; 270: sx=W-1-y sy=x
        bool xback = turn == 90 || turn == 180, yback = turn == 180 || turn == 270;
        auto X = line(pw, rw, xback != mirror), Y = line(ph, rh, yback);
        int dx = (side ? pitch : n), dy = (side ? n : pitch);
        for (int y = 0; y < ph; y++) {
            BYTE *d = dst + (size_t)dpitch * y;
            const BYTE *row = src + (size_t)Y[y].i * dy;
            int fy = Y[y].f;
            for (int x = 0; x < pw; x++) {
                const BYTE *p = row + (size_t)X[x].i * dx;
                int fx = X[x].f;
                for (int c = 0; c < n; c++, p++) {
                    int a = p[0] * (256 - fx) + p[dx] * fx, b = p[dy] * (256 - fx) + p[dx + dy] * fx;
                    *d++ = (BYTE)((a * (256 - fy) + b * fy + 32768) >> 16);
                }
            }
        }
    };
    plane(s.px.data(), s.w, s.h, s.w, 1, out.data() + (size_t)w * oy + ox, w, dw, dh);
    plane(s.px.data() + (size_t)s.w * s.h, s.w / 2, s.h / 2, s.w, 2, out.data() + (size_t)w * h + (size_t)w * (oy / 2) + ox, w, dw / 2, dh / 2);
}

static BYTE clip(int v) { return (BYTE)(v < 0 ? 0 : v > 255 ? 255 : v); }

/** Shown while nothing comes from the phone. */
static Pic text_picture(const W &text) {
    const int w = 1280, h = 720;
    BITMAPINFO bi = {};
    bi.bmiHeader = {sizeof(BITMAPINFOHEADER), w, -h, 1, 32, BI_RGB};
    BYTE *px = nullptr;
    HDC dc = CreateCompatibleDC(nullptr);
    HBITMAP bm = CreateDIBSection(dc, &bi, DIB_RGB_COLORS, (void **)&px, nullptr, 0);
    if (!bm) {
        DeleteDC(dc);
        return nullptr;
    }
    HGDIOBJ was = SelectObject(dc, bm);
    RECT all = {0, 0, w, h}, top = {0, 270, w, 350}, low = {40, 370, w - 40, 460};
    HBRUSH bg = CreateSolidBrush(RGB(28, 32, 40));
    FillRect(dc, &all, bg);
    DeleteObject(bg);
    SetBkMode(dc, TRANSPARENT);
    auto draw = [&](const W &s, RECT r, int size, int weight, COLORREF c) {
        HFONT f = CreateFontW(-size, 0, 0, 0, weight, 0, 0, 0, DEFAULT_CHARSET, 0, 0, ANTIALIASED_QUALITY, 0, L"Segoe UI");
        HGDIOBJ old = SelectObject(dc, f);
        SetTextColor(dc, c);
        DrawTextW(dc, s.c_str(), (int)s.size(), &r, DT_CENTER | DT_WORDBREAK | DT_NOPREFIX);
        DeleteObject(SelectObject(dc, old));
    };
    draw(L"ADB Manager", top, 60, FW_SEMIBOLD, RGB(255, 255, 255));
    draw(text, low, 34, FW_NORMAL, RGB(170, 178, 192));
    GdiFlush();
    auto p = std::make_shared<Picture>();
    p->w = w;
    p->h = h;
    p->px.resize((size_t)w * h * 3 / 2);
    BYTE *Y = p->px.data(), *C = Y + (size_t)w * h;
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            const BYTE *q = px + ((size_t)y * w + x) * 4;
            int b = q[0], g = q[1], r = q[2];
            Y[(size_t)y * w + x] = clip(((66 * r + 129 * g + 25 * b + 128) >> 8) + 16);
            if (!(x & 1) && !(y & 1)) {
                C[(size_t)(y / 2) * w + x] = clip(((-38 * r - 74 * g + 112 * b + 128) >> 8) + 128);
                C[(size_t)(y / 2) * w + x + 1] = clip(((112 * r - 94 * g - 18 * b + 128) >> 8) + 128);
            }
        }
    SelectObject(dc, was);
    DeleteObject(bm);
    DeleteDC(dc);
    return p;
}

static void picture_for(int w, int h, Bytes &out) {
    Pic p;
    bool mirror;
    {
        std::lock_guard<std::mutex> g(g_pic_lock);
        bool live = g_pic && GetTickCount64() - g_pic_time < 3000;
        p = live ? g_pic : g_idle;
        mirror = live && g_mirror;
    }
    if (p) compose(*p, mirror, w, h, out);
    else {
        out.assign((size_t)w * h * 3 / 2, 128);
        memset(out.data(), 16, (size_t)w * h);
    }
}

static void preview_loop() {
    const int w = 480, h = 270;
    UINT64 seen = 0;
    Bytes nv, rgb((size_t)w * h * 3);
    for (;; Sleep(66)) {
        {
            std::lock_guard<std::mutex> g(g_pic_lock);
            if (!g_preview || seen == g_pic_no) continue;
            seen = g_pic_no;
        }
        picture_for(w, h, nv);
        const BYTE *C = nv.data() + (size_t)w * h;
        BYTE *d = rgb.data();
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++, d += 3) {
                int l = 298 * (nv[(size_t)y * w + x] - 16) + 128, u = C[(size_t)(y / 2) * w + (x & ~1)] - 128, v = C[(size_t)(y / 2) * w + (x | 1)] - 128;
                d[0] = clip((l + 409 * v) >> 8);
                d[1] = clip((l - 100 * u - 208 * v) >> 8);
                d[2] = clip((l + 516 * u) >> 8);
            }
        send(P_PREVIEW, rgb.data(), rgb.size(), w, h);
    }
}

// --- H.264 from the phone ---
struct Decoder {
    Ptr<IMFTransform> t;
    int w = 0, h = 0, stride = 0, rows = 0, left = 0, top = 0;  // picture, buffer, crop
    bool failed = false;

    HRESULT open(int pw, int ph) {
        drop(t.p);
        failed = false;
        HRESULT hr = CoCreateInstance(__uuidof(CMSH264DecoderMFT), nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&t));
        if (FAILED(hr)) return hr;
        Ptr<IMFAttributes> a;
        if (SUCCEEDED(t->GetAttributes(&a))) a->SetUINT32(CODECAPI_AVLowLatencyMode, TRUE);
        Ptr<IMFMediaType> in;
        MFCreateMediaType(&in);
        in->SetGUID(MF_MT_MAJOR_TYPE, MFMediaType_Video);
        in->SetGUID(MF_MT_SUBTYPE, MFVideoFormat_H264);
        in->SetUINT32(MF_MT_INTERLACE_MODE, MFVideoInterlace_MixedInterlaceOrProgressive);
        MFSetAttributeSize(in, MF_MT_FRAME_SIZE, pw, ph);
        MFSetAttributeRatio(in, MF_MT_FRAME_RATE, 30, 1);
        if (FAILED(hr = t->SetInputType(0, in, 0))) return hr;
        if (FAILED(hr = output())) return hr;
        t->ProcessMessage(MFT_MESSAGE_NOTIFY_BEGIN_STREAMING, 0);
        t->ProcessMessage(MFT_MESSAGE_NOTIFY_START_OF_STREAM, 0);
        return S_OK;
    }

    HRESULT output() {
        for (DWORD i = 0;; i++) {
            Ptr<IMFMediaType> m;
            HRESULT hr = t->GetOutputAvailableType(0, i, &m);
            if (FAILED(hr)) return hr;
            GUID sub = {};
            m->GetGUID(MF_MT_SUBTYPE, &sub);
            if (sub != MFVideoFormat_NV12) continue;
            if (FAILED(hr = t->SetOutputType(0, m, 0))) return hr;
            UINT32 fw = 0, fh = 0;
            MFGetAttributeSize(m, MF_MT_FRAME_SIZE, &fw, &fh);
            stride = (int)MFGetAttributeUINT32(m, MF_MT_DEFAULT_STRIDE, fw);
            rows = fh;
            w = fw;
            h = fh;
            left = top = 0;
            MFVideoArea ar = {};
            if (SUCCEEDED(m->GetBlob(MF_MT_MINIMUM_DISPLAY_APERTURE, (UINT8 *)&ar, sizeof ar, nullptr)) && ar.Area.cx > 0 && ar.Area.cy > 0) {
                w = ar.Area.cx;
                h = ar.Area.cy;
                left = ar.OffsetX.value & ~1;
                top = ar.OffsetY.value & ~1;
            }
            return S_OK;
        }
    }

    HRESULT feed(const BYTE *data, DWORD n, UINT64 pts, int turn) {
        Ptr<IMFMediaBuffer> b;
        Ptr<IMFSample> s;
        BYTE *p = nullptr;
        HRESULT hr = MFCreateMemoryBuffer(n, &b);
        if (FAILED(hr)) return hr;
        b->Lock(&p, nullptr, nullptr);
        memcpy(p, data, n);
        b->Unlock();
        b->SetCurrentLength(n);
        MFCreateSample(&s);
        s->AddBuffer(b);
        s->SetSampleTime((LONGLONG)pts * 10);
        s->SetSampleDuration(333333);
        hr = t->ProcessInput(0, s, 0);
        if (hr == MF_E_NOTACCEPTING) {
            take(turn);
            hr = t->ProcessInput(0, s, 0);
        }
        return FAILED(hr) ? hr : take(turn);
    }

    HRESULT take(int turn) {
        for (;;) {
            MFT_OUTPUT_STREAM_INFO info = {};
            t->GetOutputStreamInfo(0, &info);
            MFT_OUTPUT_DATA_BUFFER o = {};
            Ptr<IMFSample> s;
            if (!(info.dwFlags & (MFT_OUTPUT_STREAM_PROVIDES_SAMPLES | MFT_OUTPUT_STREAM_CAN_PROVIDE_SAMPLES))) {
                Ptr<IMFMediaBuffer> b;
                HRESULT hr = MFCreateMemoryBuffer(info.cbSize, &b);
                if (FAILED(hr)) return hr;
                MFCreateSample(&s);
                s->AddBuffer(b);
                o.pSample = s;
            }
            DWORD st = 0;
            HRESULT hr = t->ProcessOutput(0, 1, &o, &st);
            if (o.pEvents) o.pEvents->Release();
            if (hr == MF_E_TRANSFORM_NEED_MORE_INPUT) return S_OK;
            if (hr == MF_E_TRANSFORM_STREAM_CHANGE) {
                if (FAILED(hr = output())) return hr;
                continue;
            }
            if (FAILED(hr)) return hr;
            if (!s) s.p = o.pSample;
            show(s, turn);
        }
    }

    void show(IMFSample *s, int turn) {
        Ptr<IMFMediaBuffer> b;
        BYTE *p = nullptr;
        DWORD n = 0;
        if (FAILED(s->ConvertToContiguousBuffer(&b)) || FAILED(b->Lock(&p, nullptr, &n))) return;
        int pw = w & ~1, ph = h & ~1;
        if (stride > 0 && left + pw <= stride && top + ph <= rows && n >= (DWORD)(stride * rows * 3 / 2)) {
            auto pic = std::make_shared<Picture>();
            pic->w = pw;
            pic->h = ph;
            pic->turn = turn;
            pic->px.resize((size_t)pw * ph * 3 / 2);
            BYTE *d = pic->px.data();
            for (int y = 0; y < ph; y++, d += pw) memcpy(d, p + (size_t)stride * (top + y) + left, pw);
            for (int y = 0; y < ph / 2; y++, d += pw) memcpy(d, p + (size_t)stride * (rows + top / 2 + y) + left, pw);
            std::lock_guard<std::mutex> g(g_pic_lock);
            g_pic = pic;
            g_pic_time = GetTickCount64();
            g_pic_no++;
        }
        b->Unlock();
    }
};

// --- answers the camera's requests ---
static void serve(HANDLE pipe) {
    Bytes out;
    FrameRequest r;
    DWORD n = 0;
    while (ReadFile(pipe, &r, sizeof r, &n, nullptr) && n == sizeof r) {
        if (!r.width || !r.height || r.width > 4096 || r.height > 4096 || (r.width | r.height) & 1) break;
        picture_for(r.width, r.height, out);
        if (!write_all(pipe, out.data(), out.size())) break;
    }
    DisconnectNamedPipe(pipe);
    CloseHandle(pipe);
}

static W my_sid() {
    HANDLE tok = nullptr;
    BYTE buf[256];
    DWORD n = 0;
    LPWSTR s = nullptr;
    W r;
    if (OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &tok) && GetTokenInformation(tok, TokenUser, buf, sizeof buf, &n) &&
        ConvertSidToStringSidW(((TOKEN_USER *)buf)->User.Sid, &s)) {
        r = s;
        LocalFree(s);
    }
    if (tok) CloseHandle(tok);
    return r;
}

static void pipe_loop() {
    // this user, the services LocalSystem and LocalService (the camera service runs as the last one); nobody from the network
    W acl = L"D:P(D;;GA;;;NU)(A;;GA;;;" + my_sid() + L")(A;;GA;;;SY)(A;;GRGW;;;LS)";
    SECURITY_ATTRIBUTES sa = {sizeof sa, nullptr, FALSE};
    ConvertStringSecurityDescriptorToSecurityDescriptorW(acl.c_str(), SDDL_REVISION_1, &sa.lpSecurityDescriptor, nullptr);
    for (bool first = true;; first = false) {
        HANDLE p = CreateNamedPipeW(CAM_PIPE, PIPE_ACCESS_DUPLEX | (first ? FILE_FLAG_FIRST_PIPE_INSTANCE : 0),
                                    PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS, 8, 1 << 20, 4096, 0, &sa);
        if (p == INVALID_HANDLE_VALUE) {
            news("camera=error pipe " + std::to_string(GetLastError()));
            return;
        }
        if (ConnectNamedPipe(p, nullptr) || GetLastError() == ERROR_PIPE_CONNECTED) std::thread(serve, p).detach();
        else CloseHandle(p);
    }
}

// --- the phone's microphone to VB-CABLE ---
/** "CABLE Input" (render) or "CABLE Output" (capture) of VB-CABLE, not its 16 channel twin. */
static HRESULT cable(EDataFlow flow, IMMDevice **out, W *name) {
    *out = nullptr;
    Ptr<IMMDeviceEnumerator> e;
    Ptr<IMMDeviceCollection> all;
    HRESULT hr = CoCreateInstance(__uuidof(MMDeviceEnumerator), nullptr, CLSCTX_ALL, IID_PPV_ARGS(&e));
    if (FAILED(hr) || FAILED(hr = e->EnumAudioEndpoints(flow, DEVICE_STATE_ACTIVE, &all))) return hr;
    UINT n = 0;
    all->GetCount(&n);
    for (UINT i = 0; i < n; i++) {
        Ptr<IMMDevice> d;
        Ptr<IPropertyStore> ps;
        if (FAILED(all->Item(i, &d)) || FAILED(d->OpenPropertyStore(STGM_READ, &ps))) continue;
        PROPVARIANT f, a;
        PropVariantInit(&f);
        PropVariantInit(&a);
        ps->GetValue(PKEY_Device_FriendlyName, &f);
        ps->GetValue(PKEY_DeviceInterface_FriendlyName, &a);
        W full = f.vt == VT_LPWSTR ? f.pwszVal : L"", dev = a.vt == VT_LPWSTR ? a.pwszVal : L"";
        PropVariantClear(&f);
        PropVariantClear(&a);
        if (dev.find(L"VB-Audio Virtual Cable") == W::npos || full.find(L"16") != W::npos) continue;
        if (name) *name = full;
        *out = d;
        d.p = nullptr;
        return S_OK;
    }
    return HRESULT_FROM_WIN32(ERROR_NOT_FOUND);
}

static std::mutex g_snd_lock;
static std::vector<INT16> g_snd;  // 48 kHz mono, waiting to be played
static const size_t MS = 48;

/** Windows runs this thread in time also when the computer is busy: no gaps in the sound. */
static void sound_priority() {
    DWORD task = 0;
    AvSetMmThreadCharacteristicsW(L"Pro Audio", &task);
}

static HRESULT play_until_error(bool &told) {
    Ptr<IMMDevice> d;
    W name;
    HRESULT hr = cable(eRender, &d, &name);
    if (FAILED(hr)) return hr;
    Ptr<IAudioClient> c;
    Ptr<IAudioRenderClient> r;
    if (FAILED(hr = d->Activate(__uuidof(IAudioClient), CLSCTX_ALL, nullptr, (void **)&c))) return hr;
    WAVEFORMATEX f = {WAVE_FORMAT_PCM, 1, 48000, 96000, 2, 16, 0};
    if (FAILED(hr = c->Initialize(AUDCLNT_SHAREMODE_SHARED, AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM | AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY,
                                  1000000, 0, &f, nullptr))) return hr;
    UINT32 size = 0, used = 0;
    c->GetBufferSize(&size);
    if (FAILED(hr = c->GetService(IID_PPV_ARGS(&r)))) return hr;
    if (FAILED(hr = c->Start())) return hr;
    news("mic=ok " + utf8(name));
    told = false;
    bool playing = false;  // starts when 80 ms are there, so that the network's unevenness is not heard
    for (;; Sleep(5)) {
        if (FAILED(hr = c->GetCurrentPadding(&used))) return hr;
        std::lock_guard<std::mutex> g(g_snd_lock);
        if (g_snd.size() > 300 * MS) g_snd.erase(g_snd.begin(), g_snd.end() - 100 * MS);  // the phone's clock is faster, or a burst
        if (!playing && g_snd.size() >= 80 * MS) playing = true;
        if (!playing) continue;
        UINT32 n = (UINT32)std::min<size_t>(size - used, g_snd.size());
        if (used > 50 * MS || !n) {
            if (!used && g_snd.empty()) playing = false;  // ran dry: collect again
            continue;
        }
        n = std::min<UINT32>(n, 20 * MS);
        BYTE *p = nullptr;
        if (FAILED(hr = r->GetBuffer(n, &p))) return hr;
        memcpy(p, g_snd.data(), n * 2);
        g_snd.erase(g_snd.begin(), g_snd.begin() + n);
        r->ReleaseBuffer(n, 0);
    }
}

static void sound_loop() {
    CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    sound_priority();
    bool told = false;
    for (;; Sleep(3000)) {  // VB-CABLE appears after its installation without a restart of the program
        HRESULT hr = play_until_error(told);
        if (!told) news(hr == HRESULT_FROM_WIN32(ERROR_NOT_FOUND) ? "mic=none" : "mic=error " + hex(hr));
        told = true;
    }
}

// --- the program ADB Manager talks to ---
static bool read_all(void *to, size_t n) {
    for (BYTE *p = (BYTE *)to; n;) {
        DWORD k = 0;
        if (!ReadFile(g_stdin, p, (DWORD)std::min<size_t>(n, 1 << 20), &k, nullptr) || !k) return false;
        p += k;
        n -= k;
    }
    return true;
}

static IMFVirtualCamera *start_camera() {
    typedef HRESULT(WINAPI * Create)(MFVirtualCameraType, MFVirtualCameraLifetime, MFVirtualCameraAccess, LPCWSTR, LPCWSTR, const GUID *, ULONG,
                                     IMFVirtualCamera **);
    HMODULE m = LoadLibraryExW(L"mfsensorgroup.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);  // not in Windows 10
    auto create = m ? (Create)GetProcAddress(m, "MFCreateVirtualCamera") : nullptr;
    if (!create) {
        news("camera=old");
        return nullptr;
    }
    IMFVirtualCamera *cam = nullptr;
    HRESULT hr = create(MFVirtualCameraType_SoftwareCameraSource, MFVirtualCameraLifetime_Session, MFVirtualCameraAccess_CurrentUser,
                        L"ADB Manager", CAM_CLSID_TEXT, nullptr, 0, &cam);
    if (SUCCEEDED(hr)) hr = cam->Start(nullptr);
    if (FAILED(hr)) {
        if (cam) {
            cam->Remove();
            cam->Shutdown();
            cam->Release();
        }
        news(hr == E_ACCESSDENIED ? "camera=denied" : "camera=error " + hex(hr));
        return nullptr;
    }
    LPWSTR name = nullptr;
    UINT32 n = 0;
    std::string shown = "ADB Manager";
    if (SUCCEEDED(cam->GetAllocatedString(MF_DEVSOURCE_ATTRIBUTE_FRIENDLY_NAME, &name, &n))) {
        shown = utf8(name);
        CoTaskMemFree(name);
    }
    news("camera=ok " + shown);
    return cam;
}

static int run(bool camera) {
    timeBeginPeriod(1);  // Sleep(5) must not take 16 ms
    SetPriorityClass(GetCurrentProcess(), ABOVE_NORMAL_PRIORITY_CLASS);
    {
        std::lock_guard<std::mutex> g(g_pic_lock);
        g_idle = text_picture(L"");
    }
    std::thread(pipe_loop).detach();
    std::thread(sound_loop).detach();
    std::thread(preview_loop).detach();
    IMFVirtualCamera *cam = camera ? start_camera() : nullptr;
    Decoder dec;
    Bytes b;
    Head h;
    ULONGLONG said = 0;
    while (read_all(&h, sizeof h)) {
        size_t n = _byteswap_ulong(h.size);
        if (n > 16u << 20) break;
        b.resize(n);
        if (n && !read_all(b.data(), n)) break;
        int turn = _byteswap_ushort(h.turn);
        if (h.type == P_VIDEO_START && n >= 4) {
            HRESULT hr = dec.open(b[0] << 8 | b[1], b[2] << 8 | b[3]);
            if (FAILED(hr)) {
                dec.failed = true;
                news("video=error " + hex(hr));
            }
        } else if (h.type == P_VIDEO && dec.t && !dec.failed) {
            HRESULT hr = dec.feed(b.data(), (DWORD)n, _byteswap_uint64(h.pts), turn);
            if (FAILED(hr) && GetTickCount64() - said > 5000) {
                said = GetTickCount64();
                news("video=error " + hex(hr));
            }
        } else if (h.type == P_AUDIO) {
            std::lock_guard<std::mutex> g(g_snd_lock);
            const INT16 *s = (const INT16 *)b.data();
            g_snd.insert(g_snd.end(), s, s + n / 2);
            if (g_snd.size() > 2000 * MS) g_snd.erase(g_snd.begin(), g_snd.end() - 100 * MS);  // no VB-CABLE: nobody takes it
        } else if (h.type == P_IDLE) {
            std::lock_guard<std::mutex> g(g_pic_lock);
            g_pic = nullptr;
            g_pic_no++;
        } else if (h.type == P_SETUP) {  // flags: 1 mirror, 2 preview; text of the idle picture
            Pic idle = text_picture(wide(std::string((char *)b.data(), n)));
            std::lock_guard<std::mutex> g(g_pic_lock);
            g_mirror = h.flags & 1;
            g_preview = h.flags & 2;
            if (idle) g_idle = idle;
            g_pic_no++;
        }
    }
    if (cam) {
        cam->Remove();
        cam->Shutdown();
        cam->Release();
    }
    ExitProcess(0);  // the other threads never end by themselves
}

// --- installing ---
static const wchar_t *KEY = L"SOFTWARE\\ADB Manager Camera";
static const wchar_t *CLSID_KEY = L"SOFTWARE\\Classes\\CLSID\\" CAM_CLSID_TEXT;
static const wchar_t *UNINSTALL = L"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\ADB Manager Camera";
static std::string g_log;
static void say(const std::string &s) { g_log += s + "\n"; }

static W folder() {
    PWSTR p = nullptr;
    W r;
    if (SUCCEEDED(SHGetKnownFolderPath(FOLDERID_ProgramFiles, 0, nullptr, &p))) r = W(p) + L"\\ADB Manager Camera";
    CoTaskMemFree(p);
    return r;
}
static DWORD reg_dword(const wchar_t *name) {
    DWORD v = 0, n = sizeof v;
    return RegGetValueW(HKEY_LOCAL_MACHINE, KEY, name, RRF_RT_REG_DWORD, nullptr, &v, &n) ? 0 : v;
}
static bool reg_set(const wchar_t *key, const wchar_t *name, const W &v) {
    return !RegSetKeyValueW(HKEY_LOCAL_MACHINE, key, name, REG_SZ, v.c_str(), (DWORD)(v.size() + 1) * 2);
}
static void reg_set(const wchar_t *name, DWORD v) { RegSetKeyValueW(HKEY_LOCAL_MACHINE, KEY, name, REG_DWORD, &v, sizeof v); }

/** VB-CABLE as Windows' device manager knows it: also right after installing, before its sound devices appear. */
static bool cable_driver() {
    HDEVINFO s = SetupDiGetClassDevsW(nullptr, nullptr, nullptr, DIGCF_ALLCLASSES);
    if (s == INVALID_HANDLE_VALUE) return false;
    SP_DEVINFO_DATA d = {sizeof d};
    bool hit = false;
    for (DWORD i = 0; !hit && SetupDiEnumDeviceInfo(s, i, &d); i++) {
        wchar_t id[512] = {};
        if (SetupDiGetDeviceRegistryPropertyW(s, &d, SPDRP_HARDWAREID, nullptr, (BYTE *)id, sizeof id - 4, nullptr)) hit = !_wcsicmp(id, L"VBAudioVACWDM");
    }
    SetupDiDestroyDeviceInfoList(s);
    return hit;
}

static bool exists(const W &p) { return GetFileAttributesW(p.c_str()) != INVALID_FILE_ATTRIBUTES; }

/** Copy over a file that may be in use: the old one is moved aside and goes at the next restart. */
static bool put_file(const W &from, const W &to) {
    if (!_wcsicmp(from.c_str(), to.c_str()) || CopyFileW(from.c_str(), to.c_str(), FALSE)) return true;
    W old = to + L"." + std::to_wstring(GetTickCount64()) + L".old";
    if (MoveFileExW(to.c_str(), old.c_str(), 0)) MoveFileExW(old.c_str(), nullptr, MOVEFILE_DELAY_UNTIL_REBOOT);
    if (CopyFileW(from.c_str(), to.c_str(), FALSE)) return true;
    say("copy " + utf8(to) + ": " + std::to_string(GetLastError()));
    return false;
}
static void wipe(const W &dir) {
    WIN32_FIND_DATAW f;
    HANDLE h = FindFirstFileW((dir + L"\\*").c_str(), &f);
    if (h == INVALID_HANDLE_VALUE) return;
    do {
        W n = f.cFileName, p = dir + L"\\" + n;
        if (n == L"." || n == L"..") continue;
        if (f.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) wipe(p);
        else if (!DeleteFileW(p.c_str())) MoveFileExW(p.c_str(), nullptr, MOVEFILE_DELAY_UNTIL_REBOOT);
    } while (FindNextFileW(h, &f));
    FindClose(h);
    if (!RemoveDirectoryW(dir.c_str())) MoveFileExW(dir.c_str(), nullptr, MOVEFILE_DELAY_UNTIL_REBOOT);
}
static bool copy_dir(const W &from, const W &to) {
    CreateDirectoryW(to.c_str(), nullptr);
    WIN32_FIND_DATAW f;
    HANDLE h = FindFirstFileW((from + L"\\*").c_str(), &f);
    if (h == INVALID_HANDLE_VALUE) return false;
    bool ok = true;
    do
        if (!(f.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)) ok &= put_file(from + L"\\" + f.cFileName, to + L"\\" + f.cFileName);
    while (FindNextFileW(h, &f));
    FindClose(h);
    return ok;
}
static W self() {
    wchar_t p[MAX_PATH * 4];
    GetModuleFileNameW(nullptr, p, ARRAYSIZE(p));
    return p;
}
static int start_and_wait(W cmd, const W &dir, DWORD ms) {
    STARTUPINFOW si = {sizeof si};
    PROCESS_INFORMATION pi = {};
    if (!CreateProcessW(nullptr, &cmd[0], nullptr, nullptr, FALSE, 0, nullptr, dir.c_str(), &si, &pi)) return -(int)GetLastError();
    DWORD code = WAIT_TIMEOUT;
    if (WaitForSingleObject(pi.hProcess, ms) == WAIT_OBJECT_0) GetExitCodeProcess(pi.hProcess, &code);
    else TerminateProcess(pi.hProcess, code);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return (int)code;
}
/** VB-Audio's own setup program, silently. True when the driver is there / gone afterwards. */
static bool vb_setup(bool install) {
    W dir = folder() + L"\\vbcable";
    int code = start_and_wait(L"\"" + dir + L"\\VBCABLE_Setup_x64.exe\" " + (install ? L"-i -h" : L"-u -h"), dir, 180000);
    for (int i = 0; i < 20 && cable_driver() != install; i++) Sleep(500);
    bool ok = cable_driver() == install;
    say(std::string("VBCABLE_Setup_x64 ") + (install ? "-i" : "-u") + ": code " + std::to_string(code) + (ok ? ", ok" : ", failed"));
    return ok;
}

enum { DONE = 0, CAMERA_FAILED = 10, MIC_FAILED = 11, REBOOT = 3010 };

static int do_setup(const W &dll, const W &mic) {
    W dir = folder();
    CreateDirectoryW(dir.c_str(), nullptr);
    put_file(self(), dir + L"\\adbm-cam.exe");  // removes everything later, even without ADB Manager
    reg_set(UNINSTALL, L"DisplayName", L"ADB Manager Camera");
    reg_set(UNINSTALL, L"Publisher", L"amanbayoff");
    reg_set(UNINSTALL, L"DisplayIcon", dir + L"\\adbm-cam.exe");
    reg_set(UNINSTALL, L"UninstallString", L"\"" + dir + L"\\adbm-cam.exe\" remove --camera --mic");
    if (!dll.empty()) {
        W to = dir + L"\\vcam.dll";
        if (!put_file(dll, to) || !reg_set(CLSID_KEY, nullptr, L"ADB Manager Camera") ||
            !reg_set((W(CLSID_KEY) + L"\\InprocServer32").c_str(), nullptr, to) ||
            !reg_set((W(CLSID_KEY) + L"\\InprocServer32").c_str(), L"ThreadingModel", L"Both")) {
            say("camera: registration failed");
            return CAMERA_FAILED;
        }
        reg_set(L"camera", CAM_VERSION);
        say("camera: ok");
    }
    if (!mic.empty()) {
        if (cable_driver()) say("mic: VB-CABLE is installed already");
        else {
            if (!copy_dir(mic, dir + L"\\vbcable") || !vb_setup(true)) return MIC_FAILED;
            reg_set(L"mic", 1);  // ours: removed together with the camera
            return REBOOT;
        }
    }
    return DONE;
}

static int do_remove(bool camera, bool mic) {
    int code = DONE;
    if (mic && reg_dword(L"mic")) {  // a VB-CABLE the user had before stays
        if (cable_driver()) {
            if (!vb_setup(false)) return MIC_FAILED;
            code = REBOOT;
        }
        RegDeleteKeyValueW(HKEY_LOCAL_MACHINE, KEY, L"mic");
        wipe(folder() + L"\\vbcable");
    }
    if (camera) {
        RegDeleteTreeW(HKEY_LOCAL_MACHINE, CLSID_KEY);
        RegDeleteKeyValueW(HKEY_LOCAL_MACHINE, KEY, L"camera");
        W dll = folder() + L"\\vcam.dll";
        if (exists(dll) && !DeleteFileW(dll.c_str())) MoveFileExW(dll.c_str(), nullptr, MOVEFILE_DELAY_UNTIL_REBOOT);
        say("camera: removed");
    }
    if (!reg_dword(L"mic") && !reg_dword(L"camera")) {
        RegDeleteTreeW(HKEY_LOCAL_MACHINE, KEY);
        RegDeleteTreeW(HKEY_LOCAL_MACHINE, UNINSTALL);
        wipe(folder());
    }
    return code;
}

static bool elevated() {
    HANDLE t = nullptr;
    TOKEN_ELEVATION e = {};
    DWORD n = 0;
    bool r = OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &t) && GetTokenInformation(t, TokenElevation, &e, sizeof e, &n) && e.TokenIsElevated;
    if (t) CloseHandle(t);
    return r;
}

/** The same command again as administrator (Windows asks the user). Its text comes back through a file. */
static int as_admin(int argc, wchar_t **argv) {
    wchar_t tmp[MAX_PATH], log[MAX_PATH];
    GetTempPathW(MAX_PATH, tmp);
    GetTempFileNameW(tmp, L"adb", 0, log);
    W args;
    for (int i = 1; i < argc; i++) args += L"\"" + W(argv[i]) + L"\" ";
    args += L"--log \"" + W(log) + L"\"";
    W me = self();
    SHELLEXECUTEINFOW x = {sizeof x};
    x.fMask = SEE_MASK_NOCLOSEPROCESS | SEE_MASK_NOASYNC;
    x.lpVerb = L"runas";
    x.lpFile = me.c_str();
    x.lpParameters = args.c_str();
    x.nShow = SW_HIDE;
    if (!ShellExecuteExW(&x)) {
        int e = (int)GetLastError();
        DeleteFileW(log);
        return e;  // 1223: the user said no
    }
    DWORD code = 1;
    WaitForSingleObject(x.hProcess, INFINITE);
    GetExitCodeProcess(x.hProcess, &code);
    CloseHandle(x.hProcess);
    if (FILE *f = _wfopen(log, L"rb")) {
        char b[4096];
        write_all(g_stdout, b, fread(b, 1, sizeof b, f));
        fclose(f);
    }
    DeleteFileW(log);
    return (int)code;
}

static DWORD build_number() {
    typedef LONG(WINAPI * F)(OSVERSIONINFOW *);
    OSVERSIONINFOW v = {sizeof v};
    auto f = (F)GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "RtlGetVersion");
    if (f) f(&v);
    return v.dwBuildNumber;
}

static int state() {
    Ptr<IMMDevice> d;
    W name;
    bool mic = SUCCEEDED(cable(eRender, &d, &name));
    HMODULE m = LoadLibraryExW(L"mfsensorgroup.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
    DWORD cam = exists(folder() + L"\\vcam.dll") ? reg_dword(L"camera") : 0;
    std::string s = "build=" + std::to_string(build_number()) + "\nsupported=" + (m && GetProcAddress(m, "MFCreateVirtualCamera") ? "1" : "0") +
                    "\ncamera=" + std::to_string(cam) + "\nwant=" + std::to_string(CAM_VERSION) + "\nmic=" + (mic ? "2" : cable_driver() ? "1" : "0") +
                    "\nours=" + std::to_string(reg_dword(L"mic")) + "\n";
    write_all(g_stdout, s.data(), s.size());
    return 0;
}

// --- tests: what another program sees ---
static int probe(int count, const W &file, UINT32 want_w, bool list) {
    Ptr<IMFAttributes> a;
    MFCreateAttributes(&a, 1);
    a->SetGUID(MF_DEVSOURCE_ATTRIBUTE_SOURCE_TYPE, MF_DEVSOURCE_ATTRIBUTE_SOURCE_TYPE_VIDCAP_GUID);
    IMFActivate **all = nullptr;
    UINT32 n = 0;
    HRESULT hr = MFEnumDeviceSources(a, &all, &n);
    printf("devices: %u (%s)\n", n, hex(hr).c_str());
    IMFActivate *hit = nullptr;
    for (UINT32 i = 0; i < n; i++) {
        LPWSTR s = nullptr;
        UINT32 k = 0;
        all[i]->GetAllocatedString(MF_DEVSOURCE_ATTRIBUTE_FRIENDLY_NAME, &s, &k);
        printf("  [%s]\n", s ? utf8(s).c_str() : "?");
        if (s && wcsstr(s, L"ADB Manager")) hit = all[i];
        CoTaskMemFree(s);
    }
    if (list) return hit ? 0 : 3;
    if (!hit) return 3;
    Ptr<IMFMediaSource> src;
    if (FAILED(hr = hit->ActivateObject(IID_PPV_ARGS(&src)))) return printf("activate %s\n", hex(hr).c_str()), 4;
    Ptr<IMFSourceReader> rd;
    if (FAILED(hr = MFCreateSourceReaderFromMediaSource(src, nullptr, &rd))) return printf("reader %s\n", hex(hr).c_str()), 5;
    UINT32 w = 0, h = 0;
    for (DWORD i = 0;; i++) {
        Ptr<IMFMediaType> t;
        if (FAILED(rd->GetNativeMediaType((DWORD)MF_SOURCE_READER_FIRST_VIDEO_STREAM, i, &t))) break;
        GUID g = {};
        UINT32 tw = 0, th = 0;
        t->GetGUID(MF_MT_SUBTYPE, &g);
        MFGetAttributeSize(t, MF_MT_FRAME_SIZE, &tw, &th);
        printf("  type %.4s %ux%u\n", (char *)&g.Data1, tw, th);
        if (!w && g == MFVideoFormat_NV12 && tw == want_w && SUCCEEDED(rd->SetCurrentMediaType((DWORD)MF_SOURCE_READER_FIRST_VIDEO_STREAM, nullptr, t))) w = tw, h = th;
    }
    if (!w) return 6;
    ULONGLONG t0 = GetTickCount64();
    Bytes last;
    int got = 0;
    for (int i = 0; i < count * 3 && got < count; i++) {
        DWORD idx = 0, fl = 0;
        LONGLONG ts = 0;
        Ptr<IMFSample> s;
        if (FAILED(hr = rd->ReadSample((DWORD)MF_SOURCE_READER_FIRST_VIDEO_STREAM, 0, &idx, &fl, &ts, &s))) return printf("read %s\n", hex(hr).c_str()), 7;
        if (!s) continue;
        got++;
        Ptr<IMFMediaBuffer> b;
        BYTE *p = nullptr;
        DWORD k = 0;
        s->ConvertToContiguousBuffer(&b);
        b->Lock(&p, nullptr, &k);
        last.assign(p, p + k);
        b->Unlock();
    }
    ULONGLONG ms = GetTickCount64() - t0;
    printf("frames: %d in %llu ms, %ux%u, %zu bytes\n", got, ms, w, h, last.size());
    src->Shutdown();
    if (FILE *f = _wfopen(file.c_str(), L"wb")) {
        fwrite(last.data(), 1, last.size(), f);
        fclose(f);
    }
    return got == count ? 0 : 8;
}

static int listen_mic(int ms, const W &file) {
    sound_priority();
    Ptr<IMMDevice> d;
    W name;
    HRESULT hr = cable(eCapture, &d, &name);
    if (FAILED(hr)) return printf("no CABLE Output %s\n", hex(hr).c_str()), 3;
    Ptr<IAudioClient> c;
    Ptr<IAudioCaptureClient> r;
    WAVEFORMATEX f = {WAVE_FORMAT_PCM, 1, 48000, 96000, 2, 16, 0};
    if (FAILED(hr = d->Activate(__uuidof(IAudioClient), CLSCTX_ALL, nullptr, (void **)&c)) ||
        FAILED(hr = c->Initialize(AUDCLNT_SHAREMODE_SHARED, AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM | AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY, 2000000, 0, &f, nullptr)) ||
        FAILED(hr = c->GetService(IID_PPV_ARGS(&r))) || FAILED(hr = c->Start()))
        return printf("capture %s\n", hex(hr).c_str()), 4;
    std::vector<INT16> all;
    for (ULONGLONG t = GetTickCount64(); GetTickCount64() - t < (ULONGLONG)ms; Sleep(10)) {
        BYTE *p;
        UINT32 k;
        DWORD fl;
        while (SUCCEEDED(r->GetBuffer(&p, &k, &fl, nullptr, nullptr)) && k) {
            for (UINT32 i = 0; i < k; i++) all.push_back(fl & AUDCLNT_BUFFERFLAGS_SILENT ? 0 : ((INT16 *)p)[i]);
            r->ReleaseBuffer(k);
        }
    }
    printf("%s: samples %zu\n", utf8(name).c_str(), all.size());
    if (FILE *o = _wfopen(file.c_str(), L"wb")) {
        fwrite(all.data(), 2, all.size(), o);
        fclose(o);
    }
    return 0;
}

int wmain(int argc, wchar_t **argv) {
    g_stdout = GetStdHandle(STD_OUTPUT_HANDLE);
    g_stdin = GetStdHandle(STD_INPUT_HANDLE);
    W cmd = argc > 1 ? argv[1] : L"", dll, mic, log;
    bool camera = false, sound = false;
    for (int i = 2; i < argc; i++) {
        W a = argv[i];
        bool value = i + 1 < argc && wcsncmp(argv[i + 1], L"--", 2);
        if (a == L"--camera") camera = true, dll = value ? argv[++i] : L"";
        else if (a == L"--mic") sound = true, mic = value ? argv[++i] : L"";
        else if (a == L"--log" && value) log = argv[++i];
    }
    CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    if (cmd == L"state") return state();
    if (cmd == L"setup" || cmd == L"remove") {
        if (!elevated() && log.empty()) return as_admin(argc, argv);
        int code = cmd == L"setup" ? do_setup(dll, mic) : do_remove(camera, sound);
        if (log.empty()) write_all(g_stdout, g_log.data(), g_log.size());
        else if (FILE *f = _wfopen(log.c_str(), L"wb")) {
            fwrite(g_log.data(), 1, g_log.size(), f);
            fclose(f);
        }
        return code;
    }
    HRESULT hr = MFStartup(MF_VERSION, MFSTARTUP_FULL);
    if (cmd == L"run") {
        if (FAILED(hr)) news("video=error " + hex(hr));
        return run(argc < 3 || wcscmp(argv[2], L"--no-camera"));
    }
    if (cmd == L"devices") return probe(0, L"", 0, true);
    if (cmd == L"probe" && argc > 4) return probe(_wtoi(argv[2]), argv[3], _wtoi(argv[4]), false);
    if (cmd == L"listen" && argc > 3) return listen_mic(_wtoi(argv[2]), argv[3]);
    return 2;
}
