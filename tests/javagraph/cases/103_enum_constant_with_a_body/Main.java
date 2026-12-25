public class Main {
    public static void main(String[] args) {
        State state = State.valueOf("DATA");
        System.out.println("next=" + state.read(3)); // LOG
    }
}

enum State {
    DATA(new Limits(10)) {
        @Override
        int read(int c) {
            return c + limits.top; // CAUSE: c + -> c -
        }
    },
    END(new Limits(20)) {
        @Override
        int read(int c) {
            return c;
        }
    };

    final Limits limits;

    State(Limits limits) {
        this.limits = limits;
    }

    abstract int read(int c);
}

class Limits {
    final int top;

    Limits(int top) {
        this.top = top * 2; // CAUSE: top * 2 -> top * 3
    }

    int half() { // NOT
        return top / 2; // EDIT: / 2 -> / 3
    }
}
