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
        if (i == null || STOP.equals(i.getAction())) {
            stopSelf();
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
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, Cam.class), PendingIntent.FLAG_IMMUTABLE);
        PendingIntent stop = PendingIntent.getService(this, 1, new Intent(this, CamService.class).setAction(STOP), PendingIntent.FLAG_IMMUTABLE);
        Notification n = new Notification.Builder(this, "cam").setSmallIcon(android.R.drawable.ic_menu_camera)
                .setContentTitle(Cam.text("title")).setContentText(Cam.text("notif")).setContentIntent(open).setOngoing(true)
                .addAction(new Notification.Action.Builder(null, Cam.text("stop"), stop).build()).build();
        int type = ServiceInfo.FOREGROUND_SERVICE_TYPE_CAMERA;
        if (allowed(Manifest.permission.RECORD_AUDIO)) type |= ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE;
        startForeground(1, n, type);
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
        int height = 720;
        boolean on = true, sound, torch, mirror;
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
                Mac m = Mac.getInstance("HmacSHA256");
                m.init(new SecretKeySpec(own.code.getBytes(StandardCharsets.US_ASCII), "HmacSHA256"));
                if (!MessageDigest.isEqual(m.doFinal(nonce), got)) {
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

        void serve() throws Exception {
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
                change(j);
            }
        }

        /** Only the given keys change. The answer is always the whole state: the last change wins on both sides. */
        synchronized void change(JSONObject j) {
            Video v = video;
            if (closed || v == null) return;
            cam = j.optString("cam", cam).equals("front") ? "front" : "back";
            height = j.optInt("h", height) >= 1080 ? 1080 : 720;
            on = j.optBoolean("on", on);
            sound = j.optBoolean("mic", sound);
            torch = j.optBoolean("torch", torch);
            mirror = j.optBoolean("mirror", mirror); // the computer turns the picture
            try {
                status("set", new JSONObject().put("cam", cam).put("h", height).put("on", on).put("mic", sound).put("torch", torch).put("mirror", mirror));
            } catch (org.json.JSONException e) {
                // never with these values
            }
            v.want(on ? cam : "", height, torch);
            microphone(sound);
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
