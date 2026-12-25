package app.model;

public class Unit {
    public String merge(long value) { // NOT
        return "long"; // EDIT: long -> number
    }

    public static String merge(Object value) {
        return "object"; // CAUSE: object -> thing
    }
}
