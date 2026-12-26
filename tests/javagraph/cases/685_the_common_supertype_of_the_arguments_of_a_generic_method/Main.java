import java.util.List;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        new Parcel().convert();
        var item = List.of(new Plan(), new Task()).get(0).convert();
        LOG.info("first " + item); // LOG
    }
}

interface Holder {
    Zone convert();
}

class Plan implements Holder {
    public Zone convert() {
        return new Zone();
    }
}

class Task implements Holder {
    public Zone convert() {
        return new Zone();
    }
}

class Zone {
    public String toString() {
        return "zone"; // CAUSE: "zone" -> "area"
    }
}

class Parcel {
    int convert() { // NOT
        return 1; // EDIT: 1 -> 2
    }
}
