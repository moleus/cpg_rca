import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;

public class Main {
    public static void main(String[] args) throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        new ObjectOutputStream(bytes).writeObject(new Item());
        Item copy = (Item) new ObjectInputStream(new ByteArrayInputStream(bytes.toByteArray())).readObject();
        System.out.println(copy.size); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item implements java.io.Serializable {
    transient int size;

    static int version() {
        return 3; // CAUSE: 3 -> 4
    }

    private void writeObject(ObjectOutputStream out) throws java.io.IOException {
        out.writeInt(version());
    }

    private void readObject(ObjectInputStream in) throws java.io.IOException {
        size = in.readInt();
    }
}
