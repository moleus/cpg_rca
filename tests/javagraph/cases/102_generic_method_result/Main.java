import java.util.function.Supplier;

public class Main {
    static <T> Holder<T> hold(Supplier<T> source, T sample) {
        return new Holder<T>(source.get());
    }

    public static void main(String[] args) {
        System.out.println("rate=" + hold(Tariff::new, new Tariff()).get().rate()); // LOG
    }
}

class Holder<T> {
    private final T value;

    Holder(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}

class Tariff {
    int rate() {
        return 11; // CAUSE: 11 -> 12
    }
}

class Discount {
    int rate(int day) { // NOT
        return day; // EDIT: day -> day + 1
    }
}
