import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.Serializable;

public class Main {
    public static void main(String[] args) throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        new ObjectOutputStream(bytes).writeObject(new Token());
        Token token = (Token) new ObjectInputStream(new ByteArrayInputStream(bytes.toByteArray())).readObject();
        System.out.println("lifetime=" + token.lifetime()); // LOG
    }
}

class Token implements Serializable {
    private transient int lifetime = 1;

    private void readObject(ObjectInputStream in) throws IOException, ClassNotFoundException {
        in.defaultReadObject();
        lifetime = 60; // CAUSE: = 60 -> = 90
    }

    int lifetime() {
        return lifetime;
    }

    int version() { // NOT
        return 2; // EDIT: 2 -> 3
    }
}
