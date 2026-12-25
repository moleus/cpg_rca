public class Main {
    public static void main(String[] args) {
        Journal journal = new Journal();
        try (Writer writer = new Writer(journal)) {
            writer.append("op1");
            writer.stats();
        }
        System.out.println("journal=" + journal.text); // LOG
    }
}

class Journal {
    String text = "";
}

class Writer implements AutoCloseable {
    private final Journal journal;
    private int written;

    Writer(Journal journal) {
        this.journal = journal;
    }

    void append(String op) {
        journal.text += op;
    }

    void stats() { // NOT
        written++; // EDIT: written++ -> written--
    }

    @Override
    public void close() {
        journal.text += ";END"; // CAUSE: ";END" -> ";EOF"
    }
}
