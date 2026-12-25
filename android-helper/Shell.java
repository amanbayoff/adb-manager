package io.github.amanbayoff.adbhelper;

import android.content.Context;
import android.content.ContextWrapper;
import android.os.Process;
import java.lang.reflect.Field;

/** The context of the adb shell user: the system context calls itself "android", and Android refuses that name to this user. */
class Shell extends ContextWrapper {
    Shell(Context c) {
        super(c);
    }

    @Override
    public String getPackageName() {
        return "com.android.shell";
    }

    public String getOpPackageName() { // hidden before Android 10
        return "com.android.shell";
    }

    /** The system service, asked in the name of whoever runs this code. */
    static Object service(Context c, String name) throws Exception {
        Object s = c.getSystemService(name);
        if (Process.myUid() == Process.SHELL_UID && s != null) {
            Field f = s.getClass().getDeclaredField("mContext");
            f.setAccessible(true);
            f.set(s, new Shell(c));
        }
        return s;
    }
}
