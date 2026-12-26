import java.io.ByteArrayOutputStream;

public class Main {
    public static void main(String[] args) {
        Deep frame = new Deep();
        frame.fill();
        show(frame);
        idle();
    }

    static void show(Deep frame) {
        System.out.println("length " + frame.used()); // LOG
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Frame extends ByteArrayOutputStream {
}

class Deep extends Frame {
    void fill() {
        super.count = size7();
    }

    int used() {
        Deep same = this;
        return same.count;
    }

    static int size7() {
        return 7; // CAUSE: 7 -> 8
    }
}
