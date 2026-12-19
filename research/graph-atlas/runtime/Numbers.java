import java.io.*;
import org.apache.jute.BinaryInputArchive;

public class Numbers {
    public static void record(int value, String where) {
        System.out.println("edge " + where + " " + value);
    }
    static void attempt(String mode, int size, int limit) throws IOException {
        System.out.println("case " + mode);
        byte[] raw = new byte[20];
        raw[3] = (byte) size;
        var stream = new DataInputStream(new ByteArrayInputStream(raw));
        var input = limit == 0 ? new BinaryInputArchive(stream) : new BinaryInputArchive(stream, limit, limit);
        try {
            System.out.println("result " + input.readBuffer("field").length);
        } catch (IOException e) {
            System.out.println("result " + e.getMessage());
            for (var frame : e.getStackTrace()) {
                if (frame.getClassName().equals(BinaryInputArchive.class.getName()))
                    System.out.println("frame " + frame.getMethodName() + ":" + frame.getLineNumber());
            }
        }
    }
    public static void main(String[] args) throws IOException {
        attempt("default", 16, 0);
        System.setProperty("jute.maxbuffer", "1024");
        System.setProperty("zookeeper.jute.maxbuffer.extrasize", "1024");
        attempt("after_property_change", 16, 0);
        attempt("override_small", 16, 1024);
        attempt("override_large", 16, 1 << 30);
        attempt("short_payload", 8, 1024);
    }
}
