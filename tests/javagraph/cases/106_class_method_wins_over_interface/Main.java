public class Main {
    public static void main(String[] args) {
        System.out.println("zone=" + new Moment().shifted()); // LOG
    }
}

interface Readable {
    int zone();
}

interface ReadableMoment extends Readable {
}

abstract class AbstractMoment implements Readable {
    public int zone() {
        return 3; // CAUSE: 3 -> 4
    }
}

abstract class BaseMoment extends AbstractMoment {
}

class Moment extends BaseMoment implements ReadableMoment {
    int shifted() {
        return zone() + 1;
    }

    int day() { // NOT
        return 5; // EDIT: 5 -> 6
    }
}
