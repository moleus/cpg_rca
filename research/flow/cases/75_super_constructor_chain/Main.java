public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Scanner scanner = new RegionScanner();
        scanner.advance();
        LOG.info("batch=" + scanner.batch()); // LOG
    }
}

class Scanner {
    private final int batch;
    private int position;

    Scanner(int batch) {
        this.batch = batch; // CAUSE: = batch -> = batch + 1
    }

    int batch() {
        return batch;
    }

    void advance() { // NOT
        position++; // EDIT: position++ -> position--
    }
}

class RegionScanner extends Scanner {
    RegionScanner() {
        super(100); // CAUSE: super(100) -> super(200)
    }
}
