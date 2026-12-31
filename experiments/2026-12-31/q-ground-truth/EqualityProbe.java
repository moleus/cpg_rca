import org.apache.commons.compress.archivers.zip.ZipArchiveEntry;
public class EqualityProbe {
    static boolean matches(String first, String second, boolean expected) {
        var a = new ZipArchiveEntry("sample");
        var b = new ZipArchiveEntry("sample");
        a.setComment(first);
        b.setComment(second);
        return a.equals(b) == expected && b.equals(a) == expected;
    }
    public static void main(String[] args) {
        System.out.println("empty " + (matches(null, "", true) ? "ok" : "value"));
        System.out.println("different " + (matches("x", "y", false) ? "ok" : "value"));
        System.out.println("equal " + (matches("x", "x", true) ? "ok" : "value"));
    }
}
