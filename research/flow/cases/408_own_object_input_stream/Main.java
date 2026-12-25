import java.io.*;

public class Main {
    static final Logger LOG = new Logger();
    static String state = "none";

    public static void main(String[] args) throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        new ObjectOutputStream(bytes).writeObject(new Item());
        if (enabled()) {
            new Loader(new ByteArrayInputStream(bytes.toByteArray())).readObject();
        }
        show();
        ping();
    }

    static void show() {
        LOG.info(state); // LOG
    }

    static boolean enabled() {
        return true; // CAUSE: true -> false
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item implements Serializable {
    private Object readResolve() {
        Main.state = "read";
        return this;
    }
}

class Loader extends ObjectInputStream {
    Loader(InputStream in) throws IOException {
        super(in);
    }

    @Override
    protected Class<?> resolveClass(ObjectStreamClass c) throws ClassNotFoundException {
        return Class.forName(c.getName(), false, Main.class.getClassLoader());
    }
}
