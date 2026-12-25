package io.github.amanbayoff.adbhelper;

import android.content.Context;
import android.hardware.camera2.CameraAccessException;
import android.hardware.camera2.CameraCaptureSession;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraDevice;
import android.hardware.camera2.CameraManager;
import android.hardware.camera2.CaptureRequest;
import android.hardware.camera2.params.OutputConfiguration;
import android.hardware.camera2.params.SessionConfiguration;
import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaFormat;
import android.os.Bundle;
import android.os.Handler;
import android.util.Range;
import android.util.Size;
import android.view.OrientationEventListener;
import android.view.Surface;
import java.nio.ByteBuffer;
import java.util.Collections;
import java.util.concurrent.Executor;
import org.json.JSONObject;

/** Camera to H.264. Everything runs on one thread (work); a change of camera or size opens it again. */
class Video implements Runnable, Executor {
    final CamService own;
    final CamService.Client client;
    final Handler work;
    final CameraManager manager;
    final Tilt tilt;

    // wishes, set from the network thread
    volatile String wantCam;
    volatile int wantHeight;
    volatile boolean wantTorch;

    String cam;
    int height;
    boolean torch, front;
    volatile boolean hasTorch; // also for the phone's window
    int sensor;
    volatile int device; // degrees clockwise the phone is held at
    Shot shot;

    Video(CamService own, CamService.Client client, Handler work) {
        this.own = own;
        this.client = client;
        this.work = work;
        manager = (CameraManager) own.getSystemService(Context.CAMERA_SERVICE);
        tilt = new Tilt(this, own);
        tilt.enable();
    }

    /** cam "": no picture for now, the sound goes on; null: the end. */
    void want(String cam, int height, boolean torch) {
        wantCam = cam;
        wantHeight = height >= 1080 ? 1080 : 720;
        wantTorch = torch;
        work.removeCallbacks(this);
        work.post(this);
    }

    @Override
    public void execute(Runnable r) {
        work.post(r);
    }

    void keyFrame() {
        Shot s = shot;
        if (s != null) s.keyFrame();
    }

    @Override
    public void run() {
        String c = wantCam;
        if (c == null) {
            tilt.disable();
            stop();
            return;
        }
        if (c.isEmpty()) {
            if (c.equals(cam)) return;
            stop();
            cam = c;
            hasTorch = false;
            try {
                client.status("video", new JSONObject().put("on", false)); // after the last picture
            } catch (org.json.JSONException e) {
                // never with these values
            }
            return;
        }
        if (shot != null && c.equals(cam) && wantHeight == height) {
            if (torch != wantTorch) {
                torch = wantTorch;
                shot.repeat();
                tell(null);
            }
            return;
        }
        stop();
        cam = c;
        height = wantHeight;
        torch = wantTorch;
        try {
            shot = new Shot(this, find(c.equals("front")));
        } catch (Exception e) {
            failed("camera: " + e);
        }
    }

    void stop() {
        if (shot != null) shot.close();
        shot = null;
    }

    /** Said to the computer, then tried again: another app may have taken the camera for a while. */
    void failed(String why) {
        stop();
        client.status("error", why);
        work.removeCallbacks(this);
        if (wantCam != null && !wantCam.isEmpty()) work.postDelayed(this, 2000);
    }

    void tell(Size s) {
        try {
            JSONObject j = new JSONObject().put("cam", front ? "front" : "back").put("torch", torch && hasTorch).put("has_torch", hasTorch);
            if (s != null) j.put("w", s.getWidth()).put("h", s.getHeight());
            client.status("video", j);
        } catch (org.json.JSONException e) {
            // never with these values
        }
    }

    String find(boolean wantFront) throws CameraAccessException {
        String any = null;
        for (String id : manager.getCameraIdList()) {
            Integer f = manager.getCameraCharacteristics(id).get(CameraCharacteristics.LENS_FACING);
            if (any == null) any = id;
            if (f != null && f == (wantFront ? CameraCharacteristics.LENS_FACING_FRONT : CameraCharacteristics.LENS_FACING_BACK)) return id;
        }
        if (any == null) throw new IllegalStateException("no camera");
        return any; // a phone with one camera only
    }

    /** Degrees clockwise that make the picture upright. */
    int turn() {
        return ((sensor + (front ? -device : device)) % 360 + 360) % 360;
    }

    static class Tilt extends OrientationEventListener {
        final Video v;

        Tilt(Video v, Context c) {
            super(c);
            this.v = v;
        }

        @Override
        public void onOrientationChanged(int d) {
            if (d == ORIENTATION_UNKNOWN) return; // lying flat: as before
            int far = Math.abs(d - v.device);
            if (Math.min(far, 360 - far) > 55) v.device = (d + 45) / 90 * 90 % 360; // 55, not 45: no flicker at the edge
        }
    }

    /** One opened camera with its encoder. */
    static class Shot extends MediaCodec.Callback {
        final Video v;
        final Size size;
        final MediaCodec codec;
        final Surface surface;
        final Range<Integer> fps;
        CameraDevice device;
        CameraCaptureSession session;
        boolean closed;
        byte[] head = new byte[0]; // SPS and PPS

        Shot(Video v, String id) throws Exception {
            this.v = v;
            CameraCharacteristics c = v.manager.getCameraCharacteristics(id);
            Integer facing = c.get(CameraCharacteristics.LENS_FACING), sensor = c.get(CameraCharacteristics.SENSOR_ORIENTATION);
            Boolean flash = c.get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
            v.front = facing != null && facing == CameraCharacteristics.LENS_FACING_FRONT;
            v.sensor = sensor == null ? 0 : sensor;
            v.hasTorch = flash != null && flash;
            size = size(c.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP).getOutputSizes(MediaCodec.class), v.height);
            fps = fps(c.get(CameraCharacteristics.CONTROL_AE_AVAILABLE_TARGET_FPS_RANGES));
            codec = MediaCodec.createEncoderByType("video/avc");
            boolean ok = false;
            try {
                MediaFormat f = MediaFormat.createVideoFormat("video/avc", size.getWidth(), size.getHeight());
                f.setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
                f.setInteger(MediaFormat.KEY_BIT_RATE, size.getHeight() > 720 ? 10000000 : 5000000);
                f.setInteger(MediaFormat.KEY_FRAME_RATE, 30);
                f.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 2);
                f.setInteger(MediaFormat.KEY_MAX_B_FRAMES, 0);
                f.setInteger(MediaFormat.KEY_PRIORITY, 0);
                f.setInteger(MediaFormat.KEY_COLOR_STANDARD, MediaFormat.COLOR_STANDARD_BT601_NTSC);
                f.setInteger(MediaFormat.KEY_COLOR_RANGE, MediaFormat.COLOR_RANGE_LIMITED);
                f.setInteger(MediaFormat.KEY_COLOR_TRANSFER, MediaFormat.COLOR_TRANSFER_SDR_VIDEO);
                codec.setCallback(this, v.work);
                codec.configure(f, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
                surface = codec.createInputSurface();
                codec.start();
                v.manager.openCamera(id, v, new Opened(this));
                ok = true;
            } finally {
                if (!ok) codec.release();
            }
        }

        /** The asked height at 16:9, else the nearest 16:9 size, else the nearest of all. */
        static Size size(Size[] all, int h) {
            Size best = null;
            long bestCost = Long.MAX_VALUE;
            for (Size s : all) {
                if (s.getWidth() > 1920 || s.getHeight() > 1088) continue;
                long cost = Math.abs(s.getHeight() - h) + Math.abs(s.getWidth() * 9L - s.getHeight() * 16L) / 4;
                if (cost < bestCost) {
                    bestCost = cost;
                    best = s;
                }
            }
            if (best == null) throw new IllegalStateException("no size");
            return best;
        }

        /** Up to 30 frames a second; a lower bottom lets the camera see in the dark. */
        static Range<Integer> fps(Range<Integer>[] all) {
            Range<Integer> best = null;
            if (all != null) for (Range<Integer> r : all) {
                if (r.getUpper() > 30) continue;
                if (best == null || r.getUpper() > best.getUpper()
                        || r.getUpper().equals(best.getUpper()) && Math.abs(r.getLower() - 24) < Math.abs(best.getLower() - 24)) best = r;
            }
            return best;
        }

        void repeat() {
            if (closed || session == null) return;
            try {
                CaptureRequest.Builder b = device.createCaptureRequest(CameraDevice.TEMPLATE_RECORD);
                b.addTarget(surface);
                if (fps != null) b.set(CaptureRequest.CONTROL_AE_TARGET_FPS_RANGE, fps);
                if (v.hasTorch) b.set(CaptureRequest.FLASH_MODE, v.torch ? CaptureRequest.FLASH_MODE_TORCH : CaptureRequest.FLASH_MODE_OFF);
                session.setRepeatingRequest(b.build(), null, v.work);
            } catch (Exception e) {
                v.failed("camera: " + e);
            }
        }

        void keyFrame() {
            try {
                Bundle b = new Bundle();
                b.putInt(MediaCodec.PARAMETER_KEY_REQUEST_SYNC_FRAME, 0);
                codec.setParameters(b);
            } catch (IllegalStateException e) {
                // closing
            }
        }

        void close() {
            closed = true;
            if (session != null) session.close();
            if (device != null) device.close();
            try {
                codec.stop();
            } catch (IllegalStateException e) {
                // failed before
            }
            codec.release();
            surface.release();
        }

        @Override
        public void onInputBufferAvailable(MediaCodec c, int i) {
        }

        @Override
        public void onOutputBufferAvailable(MediaCodec c, int i, MediaCodec.BufferInfo info) {
            if (closed) return;
            try {
                ByteBuffer b = c.getOutputBuffer(i);
                byte[] d = new byte[info.size];
                b.position(info.offset);
                b.get(d);
                c.releaseOutputBuffer(i, false);
                if ((info.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) != 0) {
                    head = d;
                    return;
                }
                boolean key = (info.flags & MediaCodec.BUFFER_FLAG_KEY_FRAME) != 0;
                if (key && head.length > 0) { // every key frame can start the film
                    byte[] all = java.util.Arrays.copyOf(head, head.length + d.length);
                    System.arraycopy(d, 0, all, head.length, d.length);
                    d = all;
                }
                v.client.put(new CamService.Packet(CamService.VIDEO, key ? 1 : 0, v.turn(), info.presentationTimeUs, d));
            } catch (IllegalStateException e) {
                v.failed("encoder: " + e);
            }
        }

        @Override
        public void onError(MediaCodec c, MediaCodec.CodecException e) {
            if (!closed) v.failed("encoder: " + e.getDiagnosticInfo());
        }

        @Override
        public void onOutputFormatChanged(MediaCodec c, MediaFormat f) {
        }
    }

    static class Opened extends CameraDevice.StateCallback {
        final Shot s;

        Opened(Shot s) {
            this.s = s;
        }

        @Override
        public void onOpened(CameraDevice d) {
            if (s.closed) {
                d.close();
                return;
            }
            s.device = d;
            try {
                d.createCaptureSession(new SessionConfiguration(SessionConfiguration.SESSION_REGULAR,
                        Collections.singletonList(new OutputConfiguration(s.surface)), s.v, new Ready(s)));
            } catch (Exception e) {
                s.v.failed("camera: " + e);
            }
        }

        @Override
        public void onDisconnected(CameraDevice d) {
            d.close();
            if (!s.closed) s.v.failed("busy");
        }

        @Override
        public void onError(CameraDevice d, int error) {
            d.close();
            if (!s.closed) s.v.failed(error == ERROR_CAMERA_IN_USE || error == ERROR_MAX_CAMERAS_IN_USE ? "busy" : "camera: error " + error);
        }
    }

    static class Ready extends CameraCaptureSession.StateCallback {
        final Shot s;

        Ready(Shot s) {
            this.s = s;
        }

        @Override
        public void onConfigured(CameraCaptureSession x) {
            if (s.closed) return;
            s.session = x;
            byte[] wh = ByteBuffer.allocate(4).putShort((short) s.size.getWidth()).putShort((short) s.size.getHeight()).array();
            s.v.client.put(new CamService.Packet(CamService.START, 0, 0, 0, wh));
            s.repeat();
            s.v.tell(s.size);
        }

        @Override
        public void onConfigureFailed(CameraCaptureSession x) {
            if (!s.closed) s.v.failed("camera: size " + s.size);
        }
    }
}
