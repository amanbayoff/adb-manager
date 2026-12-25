package io.github.amanbayoff.adbhelper;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.net.wifi.WifiManager;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.PowerManager;
import java.io.BufferedReader;
import java.io.DataInputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.NetworkInterface;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.json.JSONObject;

/**
 * Sends the camera and the microphone to ADB Manager; protocol in CONTRACT.md. One computer at a time, only with the code.
 * A foreground service: goes on when the screen is off.
 */
public class CamService extends Service implements Runnable {
    static final int PORT = 47123, IDLE_MS = 15 * 60 * 1000;
    static final int START = 1, VIDEO = 2, AUDIO = 3, STATUS = 4, PING = 5;
    static final String STOP = "stop";
    static volatile CamService live; // for the window

    volatile String code = "", state = "wait";
    volatile Client client;
    volatile boolean dead;
    ServerSocket server;
    Handler work;
    int wrong;

    @Override
    public IBinder onBind(Intent i) {
        return null;
    }

    @Override
    public int onStartCommand(Intent i, int flags, int id) {
        String what = i == null ? STOP : i.getAction();
        if (STOP.equals(what) || what != null && live == null) {
            stopSelf();
            return START_NOT_STICKY;
        }
        if (what != null) { // a button of the notification
            Client c = client;
            if (c != null) c.change(Cam.wish(what, c));
            return START_NOT_STICKY;
        }
        try {
            front();
        } catch (RuntimeException e) { // Android does not let it: no permission or not opened by the user
            stopSelf();
            return START_NOT_STICKY;
        }
        if (server == null && !dead) {
            live = this;
            newCode();
            HandlerThread t = new HandlerThread("camera");
            t.start();
            work = new Handler(t.getLooper());
            new Thread(this, "server").start();
        }
        return START_NOT_STICKY;
    }

    boolean allowed(String p) {
        return checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED;
    }

    void front() {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        nm.createNotificationChannel(new NotificationChannel("cam", Cam.text("title"), NotificationManager.IMPORTANCE_LOW));
        int type = ServiceInfo.FOREGROUND_SERVICE_TYPE_CAMERA;
        if (allowed(Manifest.permission.RECORD_AUDIO)) type |= ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE;
        startForeground(1, notification(), type);
    }

    PendingIntent press(String action, int n) {
        return PendingIntent.getService(this, n, new Intent(this, CamService.class).setAction(action), PendingIntent.FLAG_IMMUTABLE);
    }

    /** What goes on now; with a computer also the switches of the camera and the microphone. */
    Notification notification() {
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, Cam.class), PendingIntent.FLAG_IMMUTABLE);
        Client c = client;
        boolean talk = c != null && c.video != null;
        Notification.Builder b = new Notification.Builder(this, "cam").setSmallIcon(R.drawable.camera).setContentIntent(open).setOngoing(true)
                .setOnlyAlertOnce(true).setContentTitle(Cam.text(talk ? c.on ? "live-short" : "paused-short" : "title"))
                .setContentText(talk ? c.who() : Cam.text("notif"));
        if (talk) {
            b.setShowWhen(true).setUsesChronometer(true).setWhen(System.currentTimeMillis() - c.time());
            b.addAction(new Notification.Action.Builder(null, Cam.text(c.on ? "cam-off" : "cam-on"), press("on", 2)).build());
            b.addAction(new Notification.Action.Builder(null, Cam.text(c.sound ? "mic-off" : "mic-on"), press("mic", 3)).build());
        }
        return b.addAction(new Notification.Action.Builder(null, Cam.text("stop"), press(STOP, 1)).build()).build();
    }

    final Handler main = new Handler(android.os.Looper.getMainLooper());
    final Renew renew = new Renew(this);

    /** The notification follows, at most a few times a second: Android drops the rest. */
    void renew() {
        main.removeCallbacks(renew);
        main.postDelayed(renew, 200);
    }

    static class Renew implements Runnable {
        final CamService s;

        Renew(CamService s) {
            this.s = s;
        }

        @Override
        public void run() { // in the thread of onDestroy: never after it
            if (!s.dead && s.server != null) ((NotificationManager) s.getSystemService(NOTIFICATION_SERVICE)).notify(1, s.notification());
        }
    }

    void newCode() {
        code = String.format(Locale.ROOT, "%06d", new SecureRandom().nextInt(1000000));
        wrong = 0;
        // read by the computer over adb; other apps cannot see this folder (Android 11+)
        try {
            File tmp = new File(getExternalFilesDir(null), "cam.tmp");
            OutputStream o = new FileOutputStream(tmp);
            try {
                o.write(new JSONObject().put("port", PORT).put("code", code).toString().getBytes(StandardCharsets.UTF_8));
            } finally {
                o.close();
            }
            tmp.renameTo(new File(getExternalFilesDir(null), "cam.json"));
        } catch (Exception e) {
            // the code is on the screen too
        }
    }

    @Override
    public void onDestroy() {
        dead = true;
        if (live == this) live = null;
        new File(getExternalFilesDir(null), "cam.json").delete();
        close(server);
        Client c = client;
        if (c != null) c.end();
        if (work != null) work.getLooper().quitSafely();
        super.onDestroy();
    }

    static void close(java.io.Closeable c) {
        try {
            if (c != null) c.close();
        } catch (IOException e) {
            // closing
        }
    }

    /** Waits for the computer; ends by itself when nobody comes for a while. */
    @Override
    public void run() {
        try {
            server = new ServerSocket();
            server.setReuseAddress(true);
            server.bind(new InetSocketAddress(PORT));
            server.setSoTimeout(5000);
            long last = System.currentTimeMillis();
            while (!dead) {
                if (client != null) last = System.currentTimeMillis();
                if (System.currentTimeMillis() - last > IDLE_MS) break;
                Socket s;
                try {
                    s = server.accept();
                } catch (java.net.SocketTimeoutException e) {
                    continue;
                }
                new Client(this, s).start();
            }
        } catch (IOException e) {
            state = "port";
            try {
                Thread.sleep(8000); // the window shows why
            } catch (InterruptedException x) {
                // ending
            }
        }
        close(server);
        stopSelf();
    }

    /** Wi-Fi addresses first. */
    static String address() {
        String found = "";
        try {
            for (NetworkInterface n : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!n.isUp() || n.isLoopback()) continue;
                for (InetAddress a : Collections.list(n.getInetAddresses())) {
                    if (!(a instanceof Inet4Address) || !a.isSiteLocalAddress()) continue;
                    if (n.getName().startsWith("wlan") || n.getName().startsWith("ap")) return a.getHostAddress();
                    if (found.isEmpty() && !n.getName().startsWith("rmnet")) found = a.getHostAddress();
                }
            }
        } catch (IOException e) {
            // no network
        }
        return found;
    }

    static class Packet {
        final int type, flags, turn;
        final long pts;
        final byte[] data;

        Packet(int type, int flags, int turn, long pts, byte[] data) {
            this.type = type;
            this.flags = flags;
            this.turn = turn;
            this.pts = pts;
            this.data = data;
        }
    }

    /** One connected computer. This thread reads its wishes, Writer sends. */
    static class Client extends Thread {
        final CamService own;
        final Socket sock;
        final ArrayDeque<Packet> out = new ArrayDeque<>();
        volatile boolean closed;
        int frames; // video packets in the queue
        boolean skip; // frames are dropped until the next key frame
        volatile Video video;
        Mic mic;
        // what both sides see; changed here by the phone's window and by the computer, then told to the computer
        String cam = "back";
        int height = 720, light; // light: steps of exposure
        boolean on = true, sound, torch, mirror, lock; // lock: of the focus
        double zoom = 1;
        // who it is
        String pc = "";
        boolean usb, known; // known: came with its own key, not with the code
        long since;
        volatile Trust trust; // "remember" was pressed: waits for the other half of the key
        volatile boolean asked; // the question is answered
        volatile String micState = "off";
        PowerManager.WakeLock wake;
        WifiManager.WifiLock wifi;

        Client(CamService own, Socket sock) {
            super("client");
            this.own = own;
            this.sock = sock;
        }

        @Override
        public void run() {
            try {
                sock.setTcpNoDelay(true);
                sock.setSoTimeout(5000);
                if (hello()) serve();
            } catch (Exception e) {
                // the computer left
            } finally {
                end();
            }
        }

        /** Challenge and answer: the code itself never travels. */
        boolean hello() throws Exception {
            byte[] nonce = new byte[16];
            new SecureRandom().nextBytes(nonce);
            OutputStream o = sock.getOutputStream();
            o.write("ADBMCAM4".getBytes(StandardCharsets.US_ASCII));
            o.write(nonce);
            o.flush();
            byte[] got = new byte[32];
            new DataInputStream(sock.getInputStream()).readFully(got);
            int answer;
            synchronized (own) {
                boolean good = MessageDigest.isEqual(sign(own.code.getBytes(StandardCharsets.US_ASCII), nonce), got);
                if (!good) for (Trust.Pc p : Trust.all(own)) {
                    if (!MessageDigest.isEqual(sign(p.key, nonce), got)) continue;
                    good = known = true;
                    pc = p.name;
                }
                if (!good) {
                    answer = 0;
                    if (++own.wrong >= 5) own.newCode(); // guessing starts from zero each time
                } else if (own.client != null) {
                    answer = 2;
                } else {
                    answer = 1;
                    own.wrong = 0;
                    own.client = this;
                }
            }
            if (answer == 0) Thread.sleep(500);
            o.write(answer);
            o.flush();
            return answer == 1;
        }

        static byte[] sign(byte[] key, byte[] what) throws java.security.GeneralSecurityException {
            Mac m = Mac.getInstance("HmacSHA256");
            m.init(new SecretKeySpec(key, "HmacSHA256"));
            return m.doFinal(what);
        }

        /** Milliseconds since it connected. */
        long time() {
            return android.os.SystemClock.elapsedRealtime() - since;
        }

        /** Name of the computer and how it is connected. */
        String who() {
            return (pc.isEmpty() ? Cam.text("pc") : pc) + " · " + (usb ? "USB" : "Wi-Fi");
        }

        /** Should the window ask to remember it? Over USB nobody types a code. */
        boolean stranger() {
            return !usb && !known && !asked && trust == null && !pc.isEmpty();
        }

        /** "Yes" in the window: our half of the key. The computer answers with its own. */
        void remember() {
            Trust t = trust = new Trust();
            try {
                status("trust", new JSONObject().put("half", t.half()).put("id", Trust.id(own)).put("name", android.os.Build.MODEL));
            } catch (org.json.JSONException e) {
                // never with these values
            }
        }

        void hear(JSONObject j) throws Exception {
            if (j.has("pc") && !known) pc = j.getString("pc").replaceAll("\\p{Cntrl}", "").trim();
            if (pc.length() > 40) pc = pc.substring(0, 40);
            if (j.has("usb")) usb = j.getBoolean("usb");
            Trust t = trust;
            if (j.has("trust") && t != null) {
                byte[] key = t.key(j.getString("trust"));
                if (key != null) {
                    Trust.keep(own, pc, key);
                    known = true;
                }
                trust = null;
            }
        }

        void serve() throws Exception {
            since = android.os.SystemClock.elapsedRealtime();
            usb = sock.getInetAddress().isLoopbackAddress(); // adb; the computer may say it better
            own.state = "live";
            wake = ((PowerManager) own.getSystemService(Context.POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "adbm:camera");
            wake.acquire();
            wifi = ((WifiManager) own.getApplicationContext().getSystemService(Context.WIFI_SERVICE))
                    .createWifiLock(WifiManager.WIFI_MODE_FULL_HIGH_PERF, "adbm:camera");
            wifi.acquire();
            video = new Video(own, this, own.work);
            sock.setSoTimeout(10000); // the computer says something every 2 s
            new Writer(this).start();
            BufferedReader r = new BufferedReader(new InputStreamReader(sock.getInputStream(), StandardCharsets.UTF_8));
            String line;
            while (!closed && (line = r.readLine()) != null) {
                if (line.isEmpty()) continue; // still here
                JSONObject j = new JSONObject(line);
                if (j.optBoolean("quit")) {
                    own.stopSelf();
                    return;
                }
                hear(j);
                change(j);
            }
        }

        /** Only the given keys change. The answer is always the whole state: the last change wins on both sides. */
        synchronized void change(JSONObject j) {
            Video v = video;
            if (closed || v == null) return;
            String old = cam;
            cam = j.optString("cam", cam).equals("front") ? "front" : "back";
            if (!cam.equals(old)) { // another lens, other limits
                zoom = 1;
                light = 0;
                lock = false;
            }
            zoom = v.zoom(j.optDouble("zoom", zoom));
            light = v.light(j.optInt("light", light));
            lock = j.optBoolean("lock", lock);
            height = j.optInt("h", height) >= 1080 ? 1080 : 720;
            on = j.optBoolean("on", on);
            sound = j.optBoolean("mic", sound);
            torch = j.optBoolean("torch", torch);
            mirror = j.optBoolean("mirror", mirror); // the computer turns the picture
            try {
                status("set", new JSONObject().put("cam", cam).put("h", height).put("on", on).put("mic", sound).put("torch", torch).put("mirror", mirror)
                        .put("zoom", zoom).put("light", light).put("lock", lock));
            } catch (org.json.JSONException e) {
                // never with these values
            }
            v.wantZoom = (float) zoom;
            v.wantLight = light;
            v.wantLock = lock;
            v.want(on ? cam : "", height, torch);
            microphone(sound);
            own.renew();
        }

        void microphone(boolean on) {
            if (on == (mic != null)) return;
            if (!on) {
                mic.off = true;
                mic = null;
                heard("off");
                return;
            }
            if (!own.allowed(Manifest.permission.RECORD_AUDIO)) {
                heard("denied");
                return;
            }
            mic = new Mic(this);
            mic.start();
        }

        void heard(String s) {
            micState = s;
            status("mic", s);
        }

        void status(String key, Object value) {
            try {
                put(new Packet(STATUS, 0, 0, 0, new JSONObject().put(key, value).toString().getBytes(StandardCharsets.UTF_8)));
            } catch (org.json.JSONException e) {
                // never with these values
            }
        }

        /** A slow network loses pictures up to the next key frame, not the connection. Sound is kept longer. */
        void put(Packet p) {
            boolean ask = false;
            synchronized (out) {
                if (closed) return;
                if (p.type == START) skip = false;
                if (p.type == VIDEO) {
                    if ((p.flags & 1) != 0 && frames < 20) skip = false;
                    else if (!skip && frames >= 20) skip = ask = true;
                    if (skip) p = null;
                    else frames++;
                } else if (p.type == AUDIO && out.size() > 120) {
                    p = null;
                }
                if (p != null) out.add(p);
                out.notifyAll();
            }
            Video v = video;
            if (ask && v != null) v.keyFrame();
        }

        void end() {
            synchronized (out) {
                if (closed) return;
                closed = true;
                out.notifyAll();
            }
            close(sock);
            synchronized (this) {
                if (video != null) video.want(null, 0, false);
                if (mic != null) mic.off = true;
            }
            if (wake != null) wake.release();
            if (wifi != null && wifi.isHeld()) wifi.release();
            synchronized (own) {
                if (own.client == this) {
                    own.client = null;
                    own.state = "wait";
                }
            }
            own.renew();
        }
    }

    static class Writer extends Thread {
        final Client c;

        Writer(Client c) {
            super("writer");
            this.c = c;
        }

        @Override
        public void run() {
            try {
                OutputStream o = c.sock.getOutputStream();
                while (!c.closed) {
                    Packet p;
                    synchronized (c.out) {
                        if (c.out.isEmpty()) c.out.wait(2000);
                        p = c.out.poll();
                        if (p != null && p.type == VIDEO) c.frames--;
                    }
                    if (p == null) p = new Packet(PING, 0, 0, 0, new byte[0]);
                    ByteBuffer b = ByteBuffer.allocate(16 + p.data.length);
                    b.put((byte) p.type).put((byte) p.flags).putShort((short) p.turn).putInt(p.data.length).putLong(p.pts).put(p.data);
                    o.write(b.array());
                }
            } catch (Exception e) {
                c.end();
            }
        }
    }

    /** 48 kHz, 16 bit, one channel, in pieces of 20 ms. */
    static class Mic extends Thread {
        final Client c;
        volatile boolean off;

        Mic(Client c) {
            super("mic");
            this.c = c;
        }

        @Override
        public void run() {
            AudioRecord r = null;
            try {
                int min = AudioRecord.getMinBufferSize(48000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
                r = new AudioRecord(MediaRecorder.AudioSource.MIC, 48000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, Math.max(min, 1920 * 5));
                r.startRecording();
                if (r.getRecordingState() != AudioRecord.RECORDSTATE_RECORDING) throw new IllegalStateException("busy");
                if (!off) c.heard("on");
                byte[] b = new byte[1920];
                while (!off && !c.closed) {
                    int n = r.read(b, 0, b.length);
                    if (n < 0) throw new IllegalStateException("read " + n);
                    if (n > 0 && !off) c.put(new Packet(AUDIO, 0, 0, System.nanoTime() / 1000, java.util.Arrays.copyOf(b, n)));
                }
            } catch (RuntimeException e) {
                if (!off) c.heard("error");
            } finally {
                if (r != null) r.release();
            }
        }
    }
}
