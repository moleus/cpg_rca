import java.io.*;
import com.google.gson.stream.*;
import com.google.gson.internal.bind.*;

// Evaluation-only behavioral questions written for this audit.
public class GsonProbe {
    interface Check { boolean run() throws Exception; }
    static void report(String id, Check c) {
        try {
            System.out.println(id + " " + (c.run() ? "ok" : "value"));
        } catch (Exception e) {
            System.out.println(id + " " + e.getClass().getSimpleName());
        } catch (AssertionError e) {
            System.out.println(id + " AssertionError");
        }
    }
    static boolean number(boolean wide) throws IOException {
        var in = new JsonReader(new StringReader("[007,8]"));
        in.setLenient(true);
        in.beginArray();
        long v = wide ? in.nextLong() : in.nextInt();
        return v == 7 && in.nextInt() == 8;
    }
    static boolean boxed(boolean tree, boolean adapter, Boolean value) throws IOException {
        var text = new StringWriter();
        JsonWriter out = tree ? new JsonTreeWriter() : new JsonWriter(text);
        out.beginArray();
        if (adapter) TypeAdapters.BOOLEAN.write(out, value);
        else out.value(value);
        out.endArray();
        return ("[" + value + "]").equals(tree ? ((JsonTreeWriter) out).get().toString() : text.toString());
    }
    public static void main(String[] args) {
        switch (args[0]) {
            case "G4":
                report("read", () -> new JsonReader(new StringReader("17")).nextInt() == 17);
                report("write", () -> {
                    var text = new StringWriter();
                    new JsonWriter(text).value(17L);
                    return text.toString().equals("17");
                });
                break;
            case "G7":
                report("int", () -> number(false));
                report("long", () -> number(true));
                break;
            case "G9":
                report("stream", () -> boxed(false, false, null));
                report("tree", () -> boxed(true, false, null));
                report("adapter_stream", () -> boxed(false, true, null));
                report("adapter_tree", () -> boxed(true, true, null));
                report("stream_true", () -> boxed(false, false, true));
                report("tree_true", () -> boxed(true, false, true));
                report("adapter_stream_true", () -> boxed(false, true, true));
                report("adapter_tree_true", () -> boxed(true, true, true));
                break;
            default: throw new IllegalArgumentException();
        }
    }
}
