public class Main {
    public static void main(String[] args) {
        Offset offset = read("t-0");
        offset.validate();
        System.out.println("committed " + offset.value() + " of " + offset); // LOG
    }

    static Offset read(String partition) {
        long stored = 120; // CAUSE: = 120 -> = 12
        return new Offset(partition, stored);
    }
}

record Offset(String partition, long value) {
    void validate() { // NOT
        long copy = value;
        copy++; // EDIT: copy++ -> copy--
    }
}
