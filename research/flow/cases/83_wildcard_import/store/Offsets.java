package store;

public class Offsets {
    private long last;
    private int reads;

    public void commit() {
        last = 41L; // CAUSE: 41L -> 42L
    }

    public long last() {
        return last;
    }

    public void touch() { // NOT
        reads++; // EDIT: reads++ -> reads--
    }
}
