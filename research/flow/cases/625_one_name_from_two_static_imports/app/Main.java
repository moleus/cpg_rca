package app;

import static app.Numbers.show;
import static app.Texts.show;

public class Main {
    public static void main(String[] args) {
        System.out.println(show(5)); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
