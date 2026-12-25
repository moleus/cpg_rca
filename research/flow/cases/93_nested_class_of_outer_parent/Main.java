public class Main {
    public static void main(String[] args) {
        Service service = new Service();
        service.tick();
        System.out.println("answer=" + service.ask()); // LOG
    }
}

abstract class Base {
    int ticks;

    abstract static class Handler {
        abstract int handle();
    }

    void tick() { // NOT
        ticks++; // EDIT: ticks++ -> ticks--
    }
}

class Service extends Base {
    private final Handler handler = new Handler() {
        @Override
        int handle() {
            return 5; // CAUSE: return 5 -> return 6
        }
    };

    int ask() {
        return handler.handle();
    }
}
