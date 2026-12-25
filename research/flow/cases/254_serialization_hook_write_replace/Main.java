import java.io.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (ObjectOutputStream out = new ObjectOutputStream(bytes)) {
            out.writeObject(new Item(1));
        }
        try (ObjectInputStream in = new ObjectInputStream(new ByteArrayInputStream(bytes.toByteArray()))) {
            LOG.info("size " + ((Item) in.readObject()).size); // LOG
        }
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item implements java.io.Serializable {
    final int size;

    Item(int size) {
        this.size = size;
    }

    private Object writeReplace() {
        return new Item(size + 1); // CAUSE: size + 1 -> size + 2
    }
}
