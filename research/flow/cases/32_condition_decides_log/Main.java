public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Disk disk = new Disk();
        disk.write(95);
        disk.stamp();
        if (disk.usage() > 90) {
            LOG.warn("disk almost full"); // LOG
        }
    }
}

class Disk {
    private int used;
    private long modified;

    void write(int amount) {
        used += amount; // CAUSE: += amount -> += amount / 2
    }

    void stamp() { // NOT
        modified = 1L; // EDIT: 1L -> 2L
    }

    int usage() {
        return used;
    }
}
