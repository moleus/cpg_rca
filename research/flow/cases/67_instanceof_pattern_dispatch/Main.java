public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        handle(decode(1));
        ping();
    }

    static Command decode(int type) {
        if (type == 1) {
            return new Delete("tmp"); // CAUSE: "tmp" -> "wal"
        }
        return new Create("tmp");
    }

    static void handle(Command command) {
        if (command instanceof Delete delete) {
            LOG.warn("deleting " + delete.table); // LOG
        }
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Command {
}

class Delete extends Command {
    final String table;

    Delete(String table) {
        this.table = table;
    }
}

class Create extends Command {
    final String table;

    Create(String table) {
        this.table = table;
    }
}
