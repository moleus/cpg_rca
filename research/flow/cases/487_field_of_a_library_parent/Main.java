import java.io.ByteArrayOutputStream;

public class Main {
    public static void main(String[] args) {
        Frame frame = new Frame();
        frame.fill();
        frame.touch();
        System.out.println("length " + frame.length()); // LOG
    }
}

class Frame extends ByteArrayOutputStream {
    private int touched;

    void fill() {
        count = Limits.size();
    }

    int length() {
        return count;
    }

    void touch() { // NOT
        touched++; // EDIT: touched++ -> touched--
    }
}

class Limits {
    static int size() {
        return 7; // CAUSE: 7 -> 8
    }
}
