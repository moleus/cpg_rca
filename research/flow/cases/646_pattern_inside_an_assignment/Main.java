public class Main {
    public static void main(String[] args) {
        class Reader {
            int read(Object value) {
                int x;
                x = value instanceof Item item ? item.size : 0;
                return x;
            }
        }
        int item = new Reader().read(new Item(5));
        idle();
        System.out.println(item); // LOG
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    final int size;

    Item(int size) {
        this.size = size + 1; // CAUSE: + 1 -> + 2
    }
}
