public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        long[] offsets = new long[3];
        long[] sizes = new long[3];
        commit(offsets);
        measure(sizes);
        LOG.info("offset[1]=" + offsets[1]); // LOG
    }

    static void commit(long[] target) {
        int partition = 1;
        target[partition] = 42L; // CAUSE: 42L -> 43L
    }

    static void measure(long[] target) { // NOT
        target[1] = 7L; // EDIT: 7L -> 8L
    }
}
