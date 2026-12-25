public class Main {
    static class Batch {
        class Inner {
            int read() { // NOT
                return 7; // EDIT: 7 -> 8
            }
        }
    }

    static class Usage {
        class Inner {
            int read() {
                return 5; // CAUSE: 5 -> 6
            }
        }
    }

    public static void main(String[] args) {
        Usage usage = new Usage();
        System.out.println(usage.new Inner().read()); // LOG
    }
}
