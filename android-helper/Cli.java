package io.github.amanbayoff.adbhelper;

import android.content.Context;
import android.os.Looper;
import java.io.File;

/**
 * Same result as Dump, run by the adb shell user through app_process: nothing is installed and no window is opened,
 * so a locked screen or the freezing of background apps cannot stop it.
 * CLASSPATH=helper.apk app_process /system/bin io.github.amanbayoff.adbhelper.Cli OUTPUT_DIR [info]
 * info: no icons, only index.json (a few seconds)
 */
public class Cli {
    public static void main(String[] args) {
        try {
            File dir = new File(args[0]);
            if (!dir.isDirectory() && !dir.mkdirs()) throw new java.io.IOException("cannot create " + dir);
            Looper.prepareMainLooper();
            // hidden API, the usual way to get a Context without an app process
            Class<?> thread = Class.forName("android.app.ActivityThread");
            Object main = thread.getMethod("systemMain").invoke(null);
            Context c = (Context) thread.getMethod("getSystemContext").invoke(main);
            Dump.dump(c, dir, args.length < 2 || !args[1].equals("info"));
            System.out.println("ADBM_OK");
        } catch (Throwable e) {
            System.out.println("ADBM_FAIL " + e + (e.getCause() == null ? "" : " / " + e.getCause()));
            System.exit(1);
        }
        System.exit(0); // the system thread would keep the process alive
    }
}
