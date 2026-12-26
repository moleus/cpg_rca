import java.io.*;
import javax.crypto.*;

public class Main {
    static final Logger LOG = new Logger();
    static String state = "none";

    public static void main(String[] args) throws Exception {
        if (enabled()) {
            new SealedObject(new Item(), new NullCipher());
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
    private void writeObject(ObjectOutputStream out) {
        Main.state = "written";
    }
}
