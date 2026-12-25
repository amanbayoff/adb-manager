package io.github.amanbayoff.adbhelper;

import android.app.AppOpsManager;
import android.app.usage.StorageStats;
import android.app.usage.StorageStatsManager;
import android.app.usage.UsageStats;
import android.app.usage.UsageStatsManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.os.Build;
import android.os.Process;
import android.os.storage.StorageManager;
import android.provider.Settings;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

/** What is known about the apps of the phone: for its own window (Apps) and for the computer (Dump). */
class Info {
    static final long DAY = 24L * 3600 * 1000;
    static final String[] GROUPS = {"camera", "mic", "pin", "sms"};
    static final String[][] PERMS = { // the same groups as PERMS in tools.py
        {"android.permission.CAMERA"},
        {"android.permission.RECORD_AUDIO"},
        {"android.permission.ACCESS_FINE_LOCATION", "android.permission.ACCESS_COARSE_LOCATION", "android.permission.ACCESS_BACKGROUND_LOCATION"},
        {"android.permission.READ_SMS", "android.permission.SEND_SMS", "android.permission.RECEIVE_SMS"},
    };
    static final int ALWAYS = 1 << 8; // may see the location at any time

    // the same as CRITICAL, PROTECT_WORDS and PROTECT_PART in adbcore.py
    static final Set<String> CRITICAL = new HashSet<>(Arrays.asList(
        "android", "com.android.systemui", "com.android.settings", "com.android.launcher3",
        "com.google.android.apps.nexuslauncher", "com.android.phone", "com.android.server.telecom",
        "com.android.providers.telephony", "com.google.android.gms", "com.google.android.gsf",
        "com.android.packageinstaller", "com.google.android.packageinstaller",
        "com.android.permissioncontroller", "com.google.android.permissioncontroller",
        "com.android.inputmethod.latin", "com.google.android.inputmethod.latin",
        "com.android.shell", "com.android.externalstorage", "com.android.documentsui",
        "com.android.networkstack", "com.google.android.networkstack", "com.android.bluetooth",
        "com.android.nfc", "com.android.keychain", "com.android.location.fused",
        "com.android.se", "com.android.vending", "com.android.webview", "com.google.android.webview",
        "com.android.wifi.resources", "com.android.extservices", "com.google.android.ext.services",
        "com.android.carrierconfig", "com.android.mms.service", "com.android.ims"));
    static final Pattern WORDS = Pattern.compile("launcher|inputmethod|keyboard|systemui|telephony|telecom|dialer|incallui"
        + "|provider|packageinstaller|permissioncontroller|webview|bluetooth|nfc");
    static final Pattern PART = Pattern.compile("(^|\\.)(phone|settings|stk\\d*|gms|gsf)(\\.|$)");

    static class App {
        String pkg, label, why = ""; // why: key of the reason not to touch it
        boolean system, enabled;
        int perms; // bits of GROUPS, ALWAYS
        long first, updated;
        long used = -1; // -1: not known, 0: never
        long app = -1, data, cache; // bytes; data has the cache inside; app -1: not known
        long key; // for sorting (Apps.Order)
        ApplicationInfo info;

        long size() {
            return app < 0 ? -1 : app + data;
        }
    }

    static List<App> all(Context c) {
        PackageManager pm = c.getPackageManager();
        String home = home(pm), keys = keys(c);
        List<App> res = new ArrayList<>();
        for (PackageInfo p : pm.getInstalledPackages(PackageManager.GET_PERMISSIONS)) {
            ApplicationInfo i = p.applicationInfo;
            if (i == null || p.packageName.equals("io.github.amanbayoff.adbhelper")) continue;
            App a = new App();
            a.pkg = p.packageName;
            a.info = i;
            a.label = label(pm, i);
            a.system = (i.flags & ApplicationInfo.FLAG_SYSTEM) != 0;
            a.enabled = i.enabled;
            a.first = p.firstInstallTime;
            a.updated = p.lastUpdateTime;
            a.perms = perms(p);
            a.why = a.pkg.equals(home) ? "home" : a.pkg.equals(keys) ? "keys" : a.system ? why(a.pkg) : "";
            res.add(a);
        }
        return res;
    }

    static String label(PackageManager pm, ApplicationInfo i) {
        try {
            return pm.getApplicationLabel(i).toString();
        } catch (RuntimeException e) {
            return i.packageName;
        }
    }

    static String home(PackageManager pm) {
        ResolveInfo r = pm.resolveActivity(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME), PackageManager.MATCH_DEFAULT_ONLY);
        return r == null || r.activityInfo == null ? "" : r.activityInfo.packageName;
    }

    static String keys(Context c) {
        try {
            String s = Settings.Secure.getString(c.getContentResolver(), Settings.Secure.DEFAULT_INPUT_METHOD);
            return s == null ? "" : s.split("/")[0];
        } catch (RuntimeException e) { // no content provider for a bare process
            return "";
        }
    }

    static String why(String pkg) {
        String low = pkg.toLowerCase(java.util.Locale.ROOT);
        if (!CRITICAL.contains(pkg) && !WORDS.matcher(low).find() && !PART.matcher(low).find()) return "";
        if (low.contains("launcher")) return "home";
        if (low.contains("inputmethod") || low.contains("keyboard")) return "keys";
        if (low.matches(".*(phone|telephony|telecom|dialer|incallui|\\.ims).*")) return "calls";
        if (low.matches(".*(gms|gsf|vending|webview).*")) return "apps";
        return "system";
    }

    static int perms(PackageInfo p) {
        int r = 0;
        if (p.requestedPermissions == null || p.requestedPermissionsFlags == null) return 0;
        for (int i = 0; i < p.requestedPermissions.length; i++) {
            if ((p.requestedPermissionsFlags[i] & PackageInfo.REQUESTED_PERMISSION_GRANTED) == 0) continue;
            for (int g = 0; g < PERMS.length; g++) if (Arrays.asList(PERMS[g]).contains(p.requestedPermissions[i])) r |= 1 << g;
            if (p.requestedPermissions[i].endsWith("ACCESS_BACKGROUND_LOCATION")) r |= ALWAYS;
        }
        return r;
    }

    /** "Usage access": without it Android tells neither sizes nor times. */
    @SuppressWarnings("deprecation")
    static boolean allowed(Context c) {
        try {
            AppOpsManager m = (AppOpsManager) c.getSystemService(Context.APP_OPS_SERVICE);
            int r = m.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), c.getPackageName());
            return r == AppOpsManager.MODE_ALLOWED
                    || r == AppOpsManager.MODE_DEFAULT && c.checkCallingOrSelfPermission("android.permission.PACKAGE_USAGE_STATS") == PackageManager.PERMISSION_GRANTED;
        } catch (RuntimeException e) {
            return false;
        }
    }

    /** When each app was last open or at work (music, navigation); Android keeps about two years. */
    static void used(UsageStatsManager m, List<App> apps) {
        long now = System.currentTimeMillis();
        Map<String, UsageStats> all = m.queryAndAggregateUsageStats(now - 730 * DAY, now);
        if (all == null || all.isEmpty()) return; // not told
        for (App a : apps) {
            UsageStats s = all.get(a.pkg);
            long t = s == null ? 0 : s.getLastTimeUsed();
            if (s != null && Build.VERSION.SDK_INT >= 29) t = Math.max(t, Math.max(s.getLastTimeVisible(), s.getLastTimeForegroundServiceUsed()));
            a.used = t < DAY ? 0 : t; // 1970: never
        }
    }

    /** false: Android does not tell. */
    static boolean size(StorageStatsManager m, App a) {
        try {
            StorageStats s = m.queryStatsForPackage(StorageManager.UUID_DEFAULT, a.pkg, Process.myUserHandle());
            a.data = s.getDataBytes();
            a.cache = s.getCacheBytes();
            a.app = s.getAppBytes();
            return true;
        } catch (PackageManager.NameNotFoundException e) {
            return true; // only this one
        } catch (java.io.IOException | RuntimeException e) {
            return false;
        }
    }
}
