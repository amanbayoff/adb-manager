package io.github.amanbayoff.adbhelper;

import android.app.Activity;
import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.drawable.Drawable;
import android.os.Bundle;
import android.view.WindowManager;
import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import org.json.JSONObject;

/** Writes app labels (index.json) and icons (<package>.png) to a folder; see CONTRACT.md. Also used by Cli (no window). */
public class Dump extends Activity {
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        // invisible and not touchable; stays open until the dump is done: a finished activity leaves a cached
        // process, and Android 11+ (default on 14) freezes cached processes, so a long dump never finished
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE | WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
        new Worker(this).start();
    }

    static class Close implements Runnable {
        final Activity a;

        Close(Activity a) {
            this.a = a;
        }

        @Override
        public void run() {
            a.finish();
        }
    }

    // named class, not anonymous: d8 34.0.0 crashes on javac 21 anonymous classes
    static class Worker extends Thread {
        final Activity a;

        Worker(Activity a) {
            this.a = a;
        }

        @Override
        public void run() {
            try {
                dump(a.getApplicationContext());
            } catch (Exception e) {
                // no index.json: the PC side times out and reports it
            } finally {
                a.runOnUiThread(new Close(a));
            }
        }
    }

    static final int SIZE = 48; // the PC shows icons at 48 px

    static void dump(Context c) throws Exception {
        File dir = c.getExternalFilesDir(null);
        if (dir != null) dump(c, dir);
    }

    static void dump(Context c, File dir) throws Exception {
        File[] old = dir.listFiles();
        if (old != null) for (File f : old) if (f.getName().endsWith(".png")) f.delete();

        PackageManager pm = c.getPackageManager();
        JSONObject apps = new JSONObject();
        for (ApplicationInfo ai : pm.getInstalledApplications(0)) {
            try {
                apps.put(ai.packageName, pm.getApplicationLabel(ai).toString());
            } catch (Exception e) {
                apps.put(ai.packageName, ai.packageName);
            }
            File png = new File(dir, ai.packageName + ".png");
            try {
                Drawable d = pm.getApplicationIcon(ai);
                Bitmap bm = Bitmap.createBitmap(SIZE, SIZE, Bitmap.Config.ARGB_8888);
                d.setBounds(0, 0, SIZE, SIZE);
                d.draw(new Canvas(bm));
                OutputStream out = new FileOutputStream(png);
                try {
                    bm.compress(Bitmap.CompressFormat.PNG, 100, out);
                } finally {
                    out.close();
                    bm.recycle();
                }
            } catch (Exception e) {
                png.delete(); // contract: no icon -> no file
            }
        }

        String json = new JSONObject().put("version", 1).put("helper", 4).put("apps", apps).toString();
        File tmp = new File(dir, "index.json.tmp");
        OutputStream out = new FileOutputStream(tmp);
        try {
            out.write(json.getBytes(StandardCharsets.UTF_8));
        } finally {
            out.close();
        }
        File index = new File(dir, "index.json");
        index.delete();
        if (!tmp.renameTo(index)) throw new java.io.IOException("rename failed");
    }
}
