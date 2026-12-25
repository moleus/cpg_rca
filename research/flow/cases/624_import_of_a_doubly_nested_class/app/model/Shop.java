package app.model;

public class Shop {
    public static class Shelf {
        public static class Item {
            public String label() {
                return "a"; // CAUSE: "a" -> "b"
            }
        }
    }
}
