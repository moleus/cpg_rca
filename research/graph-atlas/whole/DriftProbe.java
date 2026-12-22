import java.net.URI;
import java.net.URISyntaxException;
import java.util.Stack;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.DOMException;

public final class DriftProbe {
    static boolean invalid(char c, boolean encode) {
        String part = encode ? String.format("%%%02X", (int)c) : Character.toString(c);
        try {
            new URI("https://example.invalid/a" + part + "b");
            return false;
        } catch (URISyntaxException expected) {
            return true;
        }
    }

    static boolean empty(int limit) {
        Stack<Integer> s = new Stack<>();
        s.push(1);
        if (s.size() > limit) s.pop();
        try {
            s.peek();
            return false;
        } catch (java.util.EmptyStackException expected) {
            return true;
        }
    }

    static boolean tab(boolean narrow) {
        String raw = "-a\t-b\n-c\r-d";
        String output = narrow ? raw.replace("\n", " ").replace("\r", " ") : raw.replaceAll("\\s+", " ");
        return output.split(" +").length != 4;
    }

    static boolean namespace(String uri) throws Exception {
        var doc = DocumentBuilderFactory.newInstance().newDocumentBuilder().newDocument();
        try {
            doc.createElementNS(uri, "p:tag");
            return false;
        } catch (DOMException e) {
            if (e.code != DOMException.NAMESPACE_ERR) throw e;
            return true;
        }
    }

    static boolean bytes(Object input) {
        try {
            byte[] data = (byte[]) input;
            return data.length == 0;
        } catch (ClassCastException expected) {
            return true;
        }
    }

    static void pair(String label, boolean fails, boolean control) {
        if (!fails || control) throw new AssertionError(label);
        System.out.println(label + ",1,0");
    }

    public static void main(String[] args) throws Exception {
        System.out.println("operator,failed,control");
        pair("stack", empty(0), empty(1));
        pair("tabs", tab(true), tab(false));
        pair("namespace", namespace(null), namespace("urn:test"));
        pair("bytes", bytes(Boolean.TRUE), bytes(new byte[] {1}));
        for (char c : new char[] {'{', '}'}) pair("uri" + (int)c, invalid(c, false), invalid(c, true));
    }
}
