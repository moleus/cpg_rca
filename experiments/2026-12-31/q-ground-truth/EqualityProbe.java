import org.apache.commons.compress.archivers.zip.ZipArchiveEntry;
public class EqualityProbe {
    static boolean same(String first, String second) {
        var a = new ZipArchiveEntry("sample");
        var b = new ZipArchiveEntry("sample");
        a.setComment(first);
        b.setComment(second);
        return a.equals(b) && b.equals(a);
    }
    public static void main(String[] args) {
        System.out.println("empty " + (same(null, "") ? "ok" : "value"));
        System.out.println("different " + (!same("x", "y") && !same("y", "x") ? "ok" : "value"));
        System.out.println("equal " + (same("x", "x") ? "ok" : "value"));
    }
}
