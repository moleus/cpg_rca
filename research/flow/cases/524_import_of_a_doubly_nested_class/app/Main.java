package app;

import app.model.Shop.Shelf.Item;

public class Main {
    public static void main(String[] args) {
        System.out.println(new Item().label()); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
