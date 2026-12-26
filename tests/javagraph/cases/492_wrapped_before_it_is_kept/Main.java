import java.io.ByteArrayOutputStream;
import java.io.FilterOutputStream;
import java.io.IOException;
import java.io.OutputStream;

public class Main {
    public static void main(String[] args) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        Archive archive = new Archive(bytes);
        archive.header();
        archive.count();
        System.out.println("bytes " + bytes); // LOG
    }
}

class Archive {
    private final OutputStream out;
    private int entries;

    Archive(OutputStream target) {
        this.out = new FilterOutputStream(target);
    }

    void header() throws IOException {
        out.write('7'); // CAUSE: '7' -> '8'
    }

    void count() { // NOT
        entries++; // EDIT: entries++ -> entries--
    }
}
