import java.io.*;
import java.rmi.MarshalledObject;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) throws Exception {
        MarshalledObject<Item> held = new MarshalledObject<>(new Item());
        if (enabled()) {
            held.get();
        }
        ping();
    }

    static boolean enabled() {
        return true; // CAUSE: return true -> return false
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item implements java.io.Serializable {
    private void readObject(ObjectInputStream in) throws IOException, ClassNotFoundException {
        Main.LOG.info("read"); // LOG
    }
}
