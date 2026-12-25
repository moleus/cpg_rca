package org.Acme.tool;

public class Item {
    public static String label() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
