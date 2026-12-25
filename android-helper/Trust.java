package io.github.amanbayoff.adbhelper;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Base64;
import java.math.BigInteger;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Computers that connect without the code. Each has its own key, agreed by Diffie-Hellman (group 14 of RFC 3526) over the
 * connection that began with the right code: who only listens to the network does not learn it.
 */
class Trust {
    static final BigInteger P = new BigInteger("FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DD"
            + "EF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7EDEE386BFB5A899FA5"
            + "AE9F24117C4B1FE649286651ECE45B3DC2007CB8A163BF0598DA48361C55D39A69163FA8FD24CF5F83655D23DCA3AD961C62F356208552BB"
            + "9ED529077096966D670C354E4ABC9804F1746C08CA18217C32905E462E36CE3BE39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9"
            + "DE2BCBF6955817183995497CEA956AE515D2261898FA051015728E5A8AACAA68FFFFFFFFFFFFFFFF", 16);
    static final BigInteger G = BigInteger.valueOf(2);

    final BigInteger secret = new BigInteger(256, new SecureRandom());

    /** Our half, for the computer. */
    String half() {
        return G.modPow(secret, P).toString(16);
    }

    /** The common key, or null if the other half is not a number that can be used. */
    byte[] key(String other) throws GeneralSecurityException {
        if (!other.matches("[0-9a-f]{1,512}")) return null;
        BigInteger b = new BigInteger(other, 16);
        if (b.compareTo(BigInteger.ONE) <= 0 || b.compareTo(P.subtract(BigInteger.ONE)) >= 0) return null;
        return MessageDigest.getInstance("SHA-256").digest(String.format(Locale.ROOT, "%0512x", b.modPow(secret, P)).getBytes());
    }

    static class Pc {
        final String name;
        final byte[] key;
        final long since;

        Pc(String name, byte[] key, long since) {
            this.name = name;
            this.key = key;
            this.since = since;
        }
    }

    static SharedPreferences store(Context c) {
        return c.getSharedPreferences("trust", Context.MODE_PRIVATE);
    }

    static List<Pc> all(Context c) {
        List<Pc> r = new ArrayList<>();
        SharedPreferences s = store(c);
        List<String> names = new ArrayList<>(s.getAll().keySet());
        Collections.sort(names);
        for (String k : names) {
            if (!k.startsWith("pc:")) continue;
            try {
                JSONObject j = new JSONObject(s.getString(k, ""));
                r.add(new Pc(k.substring(3), Base64.decode(j.getString("key"), Base64.NO_WRAP), j.getLong("since")));
            } catch (JSONException e) {
                // not ours
            }
        }
        return r;
    }

    static void keep(Context c, String name, byte[] key) throws JSONException {
        store(c).edit().putString("pc:" + name, new JSONObject().put("key", Base64.encodeToString(key, Base64.NO_WRAP))
                .put("since", System.currentTimeMillis()).toString()).apply();
    }

    static void forget(Context c, String name) {
        store(c).edit().remove("pc:" + name).apply();
    }

    /** What computers know this phone by: its address may change. */
    static synchronized String id(Context c) {
        String id = store(c).getString("id", "");
        if (id.isEmpty()) {
            id = new BigInteger(64, new SecureRandom()).toString(16);
            store(c).edit().putString("id", id).apply();
        }
        return id;
    }
}
