package ir.mahyaad.nativeapp;

import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.widget.LinearLayout;
import org.json.JSONObject;
import static ir.mahyaad.nativeapp.MainActivity.*;

final class SubjectPalette {
    private static final String[][] SUBJECTS = {
        {"فیزیک","245bb2"}, {"زیست","237445","زیست‌شناسی"}, {"شیمی","805034"},
        {"ریاضی","b52d40","ریاضیات","حسابان","هندسه","گسسته","آمار و احتمال","آمار"},
        {"دین و زندگی","8a650e","دینی","تعلیمات دینی","پیام های آسمان","هدیه آسمان"},
        {"فارسی و ادبیات","85419c","زبان و ادبیات فارسی","ادبیات فارسی","علوم و فنون ادبی","فارسی","ادبیات","نگارش","علوم و فنون"},
        {"عربی","b54c1b"}, {"زبان انگلیسی","167678","انگلیسی","زبان خارجی","زبان خارجه","زبان"},
        {"زمین‌شناسی","62702c","زمین شناسی"}, {"تاریخ","785267"}, {"جغرافیا","166e98","جغرافی"},
        {"جامعه‌شناسی","aa3e72","مطالعات اجتماعی","علوم اجتماعی","هویت اجتماعی","اجتماعی"},
        {"فلسفه","464d9e"}, {"منطق","65549a"}, {"روان‌شناسی","9a4653","روان شناسی"},
        {"اقتصاد","91602d"}, {"علوم تجربی","367761","علوم"}, {"سلامت و بهداشت","43722e","بهداشت","سلامت"},
        {"قرآن","387b88","قران"}, {"آمادگی دفاعی","63614a","دفاعی"}
    };

    private static String normalize(String value) {
        return value.replace('ي','ی').replace('ى','ی').replace('ك','ک')
            .replaceAll("[\\u064B-\\u065F\\u0670\\u0640]", "").replaceAll("[^\\p{L}]+"," ").trim();
    }

    private static String[] detect(String title, String label) {
        for (String[] row : SUBJECTS) if (row[0].equals(label)) return row;
        String normalized = " " + normalize(label + " " + title) + " ";
        int first = Integer.MAX_VALUE, length = 0;
        String[] result = null;
        for (String[] row : SUBJECTS) for (int i=0; i<row.length; i++) {
            if (i==1) continue;
            String alias = normalize(row[i]);
            int position = normalized.indexOf(" " + alias + " ");
            if (position >= 0 && (position < first || position == first && alias.length() > length)) {
                first = position;
                length = alias.length();
                result = row;
            }
        }
        return result;
    }

    static String name(String title,String label) {
        String[] result = detect(title,label);
        return result == null ? label : result[0];
    }

    static boolean valid(String color) { return color.matches("[#@][0-9a-fA-F]{6}"); }
    static boolean dark(String color) { return valid(color) && color.charAt(0)=='@'; }
    static int ink(JSONObject block) { return dark(string(block,"color")) ? WHITE : 0xff17152c; }

    static int base(JSONObject block) {
        String override = string(block,"color");
        String[] lesson = detect(string(block,"title"),string(block,"subject"));
        return Color.parseColor(valid(override) ? "#" + override.substring(1) :
            lesson == null ? "#e5e7eb" : "#" + lesson[1]);
    }

    static GradientDrawable surface(MainActivity app,JSONObject block) {
        int color=base(block);
        boolean dark=dark(string(block,"color"));
        GradientDrawable surface=app.shape(dark ? color : blend(color,.28),15);
        surface.setStroke(app.dp(1),dark ? color : blend(color,.62));
        return surface;
    }

    static void decorate(MainActivity app,LinearLayout view,JSONObject block) {
        view.setBackground(surface(app,block));
    }

    static String[][] swatches() { return SUBJECTS; }

    private static int blend(int color,double ratio) {
        return Color.rgb((int)Math.round(Color.red(color)*ratio+255*(1-ratio)),
            (int)Math.round(Color.green(color)*ratio+255*(1-ratio)),
            (int)Math.round(Color.blue(color)*ratio+255*(1-ratio)));
    }
}
