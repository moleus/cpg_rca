public class Main {
    public static void main(String[] args) {
        Store store = new Store();
        store.corrupt();
        store.note();
        System.out.println("epoch=" + store.header.epoch); // LOG
    }
}

class Header {
    int epoch = 4;
    int reads;
}

class Store {
    final Header header = new Header();

    void corrupt() {
        Header alias = header;
        alias.epoch = -1; // CAUSE: -1 -> -2
    }

    void note() { // NOT
        Header alias = header;
        alias.reads = 1; // EDIT: = 1 -> = 2
    }
}
