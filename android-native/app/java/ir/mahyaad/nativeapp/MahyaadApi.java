package ir.mahyaad.nativeapp;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class MahyaadApi {
    static final String SITE = "https://mahyaad.ir";
    private static final String BASE = SITE + "/api/v1";
    private static final String KEY = "mahyaad.session.v1";
    private final SharedPreferences store;
    private JSONObject cookies = new JSONObject();

    private static MahyaadApi instance;
    private volatile String account = "";

    static synchronized MahyaadApi shared(Context context) {
        if(instance==null) instance=new MahyaadApi(context.getApplicationContext());
        return instance;
    }

    boolean ownsSession(String id) { return !id.isEmpty() && id.equals(account) && hasSession(); }

    synchronized JSONObject backgroundIdentity() throws Exception {
        if(!hasSession()) return null;
        if(!cookies.has("access_token") && !cookies.has("refresh_token")) {
            String saved=readPrivate("cookies");
            if(saved==null) return null;
            cookies=new JSONObject(saved);
        }
        String identity=readPrivate("identity");
        if(identity==null) return null;
        JSONObject current=new JSONObject(identity);
        account=current.getString("id");
        return current;
    }

    private MahyaadApi(Context context) {
        store = context.getSharedPreferences("private_session", Context.MODE_PRIVATE);
    }

    boolean hasSession() {
        return store.contains("cookies");
    }

    synchronized JSONObject restore() throws Exception {
        try {
            cookies = new JSONObject(readPrivate("cookies"));
        } catch (Exception unreadable) {
            clear();
            throw new ApiError(401, "برای ادامه دوباره وارد شوید.");
        }
        try {
            JSONObject user = (JSONObject) call("GET", "/auth/me", null);
            saveIdentity(user);
            return user;
        } catch (IOException unavailable) {
            String saved = readPrivate("identity");
            if (saved == null) throw unavailable;
            JSONObject user = new JSONObject(saved);
            user.put("offline", true);
            return user;
        }
    }

    synchronized JSONObject login(String role, String phone, String password) throws Exception {
        clear();
        JSONObject data = (JSONObject) request("POST", "/auth/login", json("phone", phone, "password", password));
        JSONObject user = data.getJSONObject("user");
        if (!role.equals(user.optString("role"))) {
            logout();
            throw new ApiError(403, "نوع حساب با ورودی انتخاب‌شده مطابقت ندارد.");
        }
        persistCookies();
        saveIdentity(user);
        return user;
    }

    synchronized void logout() {
        try {
            call("POST", "/auth/logout", null);
        } catch (Exception ignored) {
            // Local logout still works when disconnected.
        } finally {
            clear();
        }
    }

    synchronized void clear() {
        account="";
        cookies = new JSONObject();
        store.edit().clear().commit();
    }

    synchronized Object call(String method, String path, JSONObject body) throws Exception {
        try {
            return request(method, path, body);
        } catch (ApiError error) {
            if (error.status != 401) throw error;
            try {
                if (!cookies.has("refresh_token")) throw error;
                request("POST", "/auth/refresh", null);
                persistCookies();
            } catch (ApiError expired) {
                if (expired.status == 401) clear();
                throw expired;
            }
            return request(method, path, body);
        }
    }

    private Object request(String method, String path, JSONObject payload) throws Exception {
        HttpURLConnection conn = (HttpURLConnection) new URL(BASE + path).openConnection();
        try {
            conn.setInstanceFollowRedirects(false);
            conn.setConnectTimeout(10000);
            conn.setReadTimeout(path.endsWith("/plan-draft") ? 125000 :
                path.contains("assigned-exams") || path.endsWith("/group-exams") ? 60000 : 15000);
            conn.setRequestMethod(method);
            conn.setRequestProperty("Accept", "application/json");
            List<String> values = new ArrayList<>();
            Iterator<String> names = cookies.keys();
            while (names.hasNext()) {
                String name = names.next();
                values.add(name + "=" + cookies.getString(name));
            }
            if (!values.isEmpty()) conn.setRequestProperty("Cookie", String.join("; ", values));
            if (!"GET".equals(method) && cookies.has("csrf_cookie"))
                conn.setRequestProperty("X-CSRF-Token", cookies.getString("csrf_cookie"));
            if (payload != null) {
                byte[] body = payload.toString().getBytes(StandardCharsets.UTF_8);
                conn.setDoOutput(true);
                conn.setFixedLengthStreamingMode(body.length);
                conn.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                try (OutputStream out = conn.getOutputStream()) {
                    out.write(body);
                }
            }
            int status = conn.getResponseCode();
            if (status >= 200 && status < 300) {
                for (Map.Entry<String, List<String>> header : conn.getHeaderFields().entrySet()) {
                    if (!"Set-Cookie".equalsIgnoreCase(header.getKey())) continue;
                    for (String cookie : header.getValue()) {
                        String[] pair = cookie.split(";", 2)[0].split("=", 2);
                        if (pair.length != 2 || !pair[0].matches("access_token|refresh_token|csrf_cookie")) continue;
                        if (pair[1].isEmpty()) cookies.remove(pair[0]);
                        else cookies.put(pair[0], pair[1]);
                    }
                }
            }
            int limit = path.startsWith("/assigned-exams/") && path.endsWith("-file") ? 24 * 1024 * 1024 : 12_000_000;
            String raw = readStream(status >= 400 ? conn.getErrorStream() : conn.getInputStream(), limit);
            if (status < 200 || status >= 300) {
                JSONObject info;
                try { info = new JSONObject(raw); } catch (Exception ignored) { info = new JSONObject(); }
                Object detail = info.opt("detail");
                throw new ApiError(status, detail instanceof String ? (String) detail :
                    status == 422 ? "مقادیر فرم را بررسی کنید." : "درخواست در سرور انجام نشد. دوباره تلاش کنید.");
            }
            return new JSONObject(raw).get("data");
        } finally {
            conn.disconnect();
        }
    }

    private static String readStream(InputStream stream, int limit) throws IOException {
        if (stream == null) return "";
        try (InputStream in = stream; ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            for (int n; (n = in.read(buffer)) != -1;) {
                if (out.size() + n > limit) throw new IOException("Response too large");
                out.write(buffer, 0, n);
            }
            return out.toString("UTF-8");
        }
    }

    private SecretKey key() throws Exception {
        KeyStore keys = KeyStore.getInstance("AndroidKeyStore");
        keys.load(null);
        if (keys.containsAlias(KEY)) return (SecretKey) keys.getKey(KEY, null);
        KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(KEY, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256).build());
        return generator.generateKey();
    }

    private void persistCookies() throws Exception {
        writePrivate("cookies", cookies.toString());
    }

    private void saveIdentity(JSONObject user) throws Exception {
        account=user.getString("id");
        writePrivate("identity", json("id", user.getString("id"), "role", user.getString("role"),
            "full_name", user.optString("full_name"), "status", user.optString("status"),
            "subscription_expired", user.optBoolean("subscription_expired")).toString());
    }

    void writePrivate(String key, String value) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key());
        cipher.updateAAD(key.getBytes(StandardCharsets.UTF_8));
        String encoded = Base64.encodeToString(cipher.getIV(), Base64.NO_WRAP) + "." +
            Base64.encodeToString(cipher.doFinal(value.getBytes(StandardCharsets.UTF_8)), Base64.NO_WRAP);
        if (!store.edit().putString(key, encoded).commit()) throw new IOException("Private storage unavailable");
    }

    String readPrivate(String key) throws Exception {
        String encoded = store.getString(key, null);
        if (encoded == null) return null;
        String[] parts = encoded.split("\\.", 2);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key(), new GCMParameterSpec(128, Base64.decode(parts[0], Base64.NO_WRAP)));
        cipher.updateAAD(key.getBytes(StandardCharsets.UTF_8));
        return new String(cipher.doFinal(Base64.decode(parts[1], Base64.NO_WRAP)), StandardCharsets.UTF_8);
    }

    static JSONObject json(Object... fields) {
        JSONObject result = new JSONObject();
        try {
            for (int i = 0; i < fields.length; i += 2)
                result.put((String) fields[i], fields[i + 1] == null ? JSONObject.NULL : fields[i + 1]);
        } catch (Exception error) { throw new IllegalArgumentException(error); }
        return result;
    }

    static String id(String value) {
        try { return URLEncoder.encode(value, "UTF-8"); }
        catch (Exception error) { throw new IllegalArgumentException(error); }
    }

    static final class ApiError extends Exception {
        final int status;
        ApiError(int status, String message) { super(message); this.status = status; }
    }
}
