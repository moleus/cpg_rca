public class Main {
    public static void main(String[] args) {
        Pool pool = new Pool();
        pool.current().epoch = 3;
        pool.idle();
        System.out.println("epoch=" + pool.first.epoch); // LOG
    }
}

class Slot {
    int epoch = 1;
}

class Pool {
    final Slot first = new Slot();
    final Slot second = new Slot();
    int idles;

    Slot current() {
        return first; // CAUSE: return first -> return second
    }

    void idle() { // NOT
        idles++; // EDIT: idles++ -> idles--
    }
}
