public class Main {
    static final Slot SLOT = new Slot();
    static int spins;

    public static void main(String[] args) throws InterruptedException {
        Thread reader = new Thread(() -> {
            String value = SLOT.await();
            System.out.println("received " + value); // LOG
        });
        reader.start();
        respond();
        spin();
        reader.join();
    }

    static void respond() {
        SLOT.complete("ACK-1"); // CAUSE: "ACK-1" -> "ACK-2"
    }

    static void spin() { // NOT
        spins++; // EDIT: spins++ -> spins--
    }
}

class Slot {
    private String value;

    synchronized void complete(String result) {
        value = result;
        notifyAll();
    }

    synchronized String await() {
        while (value == null) {
            try {
                wait();
            } catch (InterruptedException e) {
                throw new IllegalStateException(e);
            }
        }
        return value;
    }
}
