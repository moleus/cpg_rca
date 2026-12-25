public class Main {
    public static void main(String[] args) {
        Printer printer = new Printer();
        System.out.println("width=" + printer.width()); // LOG
    }
}

class Device {
    final int dots;

    Device() {
        dots = 80; // CAUSE: 80 -> 81
    }

    int height() { // NOT
        return dots * 2; // EDIT: * 2 -> * 3
    }
}

class Printer extends Device {
    int margin = Margins.left(); // CAUSE: Margins.left() -> 9

    int width() {
        return dots - margin;
    }
}

class Margins {
    static int left() {
        return 4; // CAUSE: 4 -> 5
    }
}
