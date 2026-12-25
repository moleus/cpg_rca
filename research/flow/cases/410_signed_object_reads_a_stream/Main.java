import java.io.*;
import java.security.*;

public class Main {
    static final Logger LOG = new Logger();
    static String state = "none";

    public static void main(String[] args) throws Exception {
        KeyPairGenerator keys = KeyPairGenerator.getInstance("EC");
        SignedObject box = new SignedObject(new Item(), keys.generateKeyPair().getPrivate(), Signature.getInstance("SHA256withECDSA"));
        if (enabled()) {
            box.getObject();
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
